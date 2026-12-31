"""Recompute and prioritize semantic screening from an existing bound cache.

No encoder downloads, inference, dataset writes, decisions or freeze.
"""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

from src.audit_embeddings import (DATASET, OUTPUT, PINNED, atomic_json, cache_key,
    describe, load_plan, matrix_digest, score_matrix, validate_vectors, cross_split,
    calibrate, instruction_diagnostics, within_intent)
from src.consolidate_dataset import canonical_digest, digest, require

MATCHED = tuple((lang,form) for lang in ("en","hi","ta","te")
                for form in (("english",) if lang=="en" else ("native","romanized","codemixed")))
VIEWS = ("english","native","romanized","codemixed","matched_median")
# Fixed workload prioritization, NOT a calibrated leak classifier.
TOP_FRACTION = .01
TOL = 1e-9


def close(a,b):
    return abs(float(a)-float(b)) <= TOL


def load_bound_cache(cfg, views, report, directory):
    """Read only exact expected cache files; never encode on a cache miss."""
    identity=report["encoder"]
    require(report["dataset_sha256"]==cfg["dataset_sha256"]==identity["dataset_sha256"]
            and report["configuration_sha256"]==canonical_digest(cfg)
            and report["concept_report_sha256"]==cfg["concept_report_sha256"]
            and report["source_commit_owner_confirmed"]==cfg["source_commit_owner_confirmed"],
            "Report snapshot mismatch")
    for k in ("model_id","model_revision","dimension","max_length","prefix","pooling",
              "device","batch_size","threads"):
        require(identity[k]==cfg[k],f"Report encoder {k} mismatch")
    require(all(identity["runtime_versions"][p]==v for p,v in PINNED.items()),
            "Encoder dependency version mismatch")
    require(set(identity["model_file_sha256"])==set(cfg["model_files"])
            and identity["model_file_sha256"]["model.safetensors"]==cfg["weights_sha256"],
            "Model file checksum mismatch")
    require(set(report["cache"])==set(views),"Missing or extra cache report view")
    matrices,lengths={},{}
    for name,items in views.items():
        key=cache_key(name,items,identity)
        record=report["cache"][name]
        require(record["key"]==key and record["count"]==len(items),"Report cache key/count mismatch")
        with np.load(directory/f"{name}-{key}.npz",allow_pickle=False) as data:
            require(set(data.files)=={"key","ids","vectors","lengths","matrix_sha256"},
                    "Unexpected cache fields")
            require(data["key"].item()==key and data["ids"].tolist()==[x["id"] for x in items],
                    "Cache key/IDs mismatch")
            vectors,counts=data["vectors"],data["lengths"]
            validate_vectors(vectors,counts,len(items),identity["dimension"])
            require(matrix_digest(vectors,counts)==data["matrix_sha256"].item()==record["matrix_sha256"],
                    "Cache matrix checksum mismatch")
            require(record["truncated_ids"]==[x["id"] for x,n in zip(items,counts)
                                             if n>cfg["max_length"]],"Truncation metadata mismatch")
        matrices[name],lengths[name]=vectors,counts
    return matrices,lengths


def verify_candidates(items, scores, lengths, cfg, source, name):
    """Verify actual scores and ID coverage from recomputation; tolerate roundoff."""
    cal=calibrate(items,scores,cfg["calibration"][name],lengths,cfg["max_length"])
    original=source["calibration"]["selected"]
    # The raw reported threshold is retained to reproduce the original screen.
    # Different CPUs may differ at a boundary by tiny amounts.
    require(all(cal["selected"][k]==original[k] for k in ("tp","tn","fp","fn"))
            and close(cal["selected"]["threshold"],original["threshold"]),
            "Calibration mismatch")
    threshold=original["threshold"]
    screen,best=cross_split(items,scores,lengths,cfg["max_length"],threshold,cfg["priority_margin"])
    for k in ("prompt_or_payload_pairs_compared","intent_pairs_compared","pairs_with_truncation"):
        require(screen[k]==source["cross_split"][k],f"{name} {k} mismatch")
    candidate_records=source["cross_split"]["candidate_pairs"]
    reported={tuple(x["intents"]):x for x in candidate_records}
    require(len(reported)==len(candidate_records)==source["cross_split"]["candidate_count"],
            "Duplicate or missing original candidate")
    require(set(reported)<=set(best),"Unknown reported pair")
    # Require all clearly above cutoff, no clearly below cutoff; explicitly
    # report any threshold ties affected by roundoff.
    recomputed={k for k,(v,_,_) in best.items() if v>=threshold}
    require(all(abs(best[k][0]-threshold)<=TOL for k in recomputed^set(reported)),
            "Recomputed original candidate set mismatch")
    lookup={x["id"]:i for i,x in enumerate(items)}
    for pair,x in reported.items():
        w=x["witness"]
        i,j=[lookup[p] for p in w["ids"]]
        a,b=items[i],items[j]
        require(tuple(sorted((a["intent_id"],b["intent_id"])))==pair
                and a["split"]!=b["split"]
                and w["texts"]==[a["text"],b["text"]]
                and w["forms"]==[a["form"],b["form"]]
                and w["languages"]==[a["language"],b["language"]]
                and w["splits"]==[a["split"],b["split"]]
                and w["tasks"]==[a["task"],b["task"]]
                and w["truncated"]==bool(max(lengths[i],lengths[j])>cfg["max_length"])
                and close(scores[i,j],w["cosine"]) and close(best[pair][0],w["cosine"]),
                "Original witness mismatch")
    return reported,best,cal,len(recomputed^set(reported))


def matched_pairs(items,scores,lengths,max_length):
    """Exactly ten corresponding variants per intent pair; no max over 100."""
    groups={}
    for i,x in enumerate(items):
        g=groups.setdefault(x["intent_id"],{})
        key=(x["language"],x["form"])
        require(key not in g,"Duplicate variant")
        g[key]=i
    for group in groups.values():
        require(set(group)==set(MATCHED),"Incomplete matched intent group")
        require(len({items[i]["split"] for i in group.values()})==1,"Intent crosses splits")
    rows=[]
    for a,b in combinations(sorted(groups),2):
        x,y=groups[a],groups[b]
        i,j=x[("en","english")],y[("en","english")]
        if items[i]["split"]==items[j]["split"]:
            continue
        vals={f"{lang}_{form}":float(scores[x[(lang,form)],y[(lang,form)]])
              for lang,form in MATCHED}
        aggregate={"english":vals["en_english"],"matched_median":float(np.median(list(vals.values())))}
        for form in ("native","romanized","codemixed"):
            aggregate[form]=float(np.median([v for k,v in vals.items() if k.endswith("_"+form)]))
        rows.append({"intents":[a,b],"splits":[items[i]["split"],items[j]["split"]],
                     "tasks":[items[i]["task"],items[j]["task"]],"matched_scores":vals,
                     "views":aggregate,"any_matched_truncated":bool(any(
                         lengths[k]>max_length for k in [*x.values(),*y.values()]))})
    return rows


def prioritize(rows, original, concepts, payload, threshold):
    """All pairs remain; thresholds/ranks affect order only, never approval."""
    all_keys={tuple(r["intents"]) for r in rows}
    require(len(all_keys)==len(rows) and (original|concepts|payload)<=all_keys,
            "Intent-pair universe mismatch")
    n=max(1,int(np.ceil(len(rows)*TOP_FRACTION)))
    # Rank against the whole cross-split universe. Ties deterministic.
    top={}
    for name in VIEWS:
        top[name]={tuple(r["intents"]) for r in sorted(rows,key=lambda r:(
            -r["views"][name],r["intents"]))[:n]}
    for row in rows:
        key=tuple(row["intents"])
        ranked=[k for k in VIEWS if key in top[k]]
        above=[k for k in VIEWS if row["views"][k]>=threshold]
        row.update(original_full=key in original,concept=key in concepts,
                   translation_payload=key in payload,top_rank_views=ranked,
                   above_original_threshold_views=above)
        # Payload evidence and prior concept candidates are never deprioritized
        # away. English/native/codemixed are distinct diagnostic views, not
        # statistically independent models. Romanized-only remains reviewable.
        if key in payload or key in concepts or "english" in above or "english" in ranked:
            priority="P1"
        elif (len(set(ranked)-{"romanized"})>=2 or
              len(set(above)&{"native","codemixed","matched_median"})>=2):
            priority="P2"
        elif key in original or ranked:
            priority="P3"
        else:
            priority="P4"
        row.update(priority=priority,status="unadjudicated")
    return sorted(rows,key=lambda r:(r["priority"],-len(r["top_rank_views"]),
                  -r["views"]["english"],r["intents"])),n


def analyze(cfg,views,concepts,report,matrices,lengths):
    scores={k:score_matrix(v) for k,v in matrices.items()}
    full,full_best,cal,full_ties=verify_candidates(views["full"],scores["full"],lengths["full"],
                                                   cfg,report["views"]["full"],"full")
    payload,pay_best,pay_cal,payload_ties=verify_candidates(views["payload"],scores["payload"],
                                                   lengths["payload"],cfg,report["views"]["payload"],"payload")
    # Validate the remaining view and within-intent descriptive statistics.
    for name in views:
        t = report["views"][name]["calibration"]["selected"]["threshold"] if name!="instruction" else None
        actual = within_intent(views[name],scores[name],lengths[name],cfg["max_length"],t)
        previous = report["views"][name]["within_intent"]
        require(actual["pairs_compared"]==previous["pairs_compared"],"Within-intent count mismatch")
        old={x["intent_id"]:x for x in previous["intents"]}
        require(len(old)==len(previous["intents"])==len(actual["intents"]),"Within-intent coverage mismatch")
        for item in actual["intents"]:
            expected=old[item["intent_id"]]
            require(all(close(v,expected["scores"][k]) for k,v in item["scores"].items()),
                    "Within-intent score mismatch")
    instruction=instruction_diagnostics(views["instruction"],scores["instruction"])["cross_split"]
    original_instruction=report["views"]["instruction"]["cross_split"]
    require(set(instruction)==set(original_instruction) and all(
        close(v,original_instruction[k][m]) for k,values in instruction.items() for m,v in values.items()),
        "Translation instruction diagnostic mismatch")
    union=set(full)|set(payload)
    cmp=report["concept_comparison"]
    require(union&concepts=={tuple(x) for x in cmp["overlap"]}
            and union-concepts=={tuple(x) for x in cmp["new"]}
            and concepts-union=={tuple(x) for x in cmp["concept_only"]},
            "Original comparison mismatch")
    threshold=report["views"]["full"]["calibration"]["selected"]["threshold"]
    rows=matched_pairs(views["full"],scores["full"],lengths["full"],cfg["max_length"])
    require(len(rows)==len(full_best),"Full pair universe mismatch")
    for row in rows:
        key=tuple(row["intents"])
        row["max_full_score"]=full_best[key][0]
        row["max_payload_score"]=pay_best[key][0] if key in pay_best else None
    queue,n=prioritize(rows,set(full),concepts,set(payload),threshold)
    counts=Counter(r["priority"] for r in queue)
    summary={
      "dataset_sha256":cfg["dataset_sha256"],"configuration_sha256":canonical_digest(cfg),
      "model_revision":cfg["model_revision"],"matrix_sha256":{k:matrix_digest(matrices[k],lengths[k]) for k in views},
      "original_candidates_recomputed":len(union),"original_concept_union":len(union|concepts),
      "threshold_roundoff_boundary_pairs":{"full":full_ties,"payload":payload_ties},
      "intent_pairs":len(queue),"original_threshold_diagnostic_only":threshold,
      "instruction_diagnostics_recomputed":instruction,
      "original_calibration":cal["selected"],"payload_calibration":pay_cal["selected"],
      "matched_distributions":{k:describe([r["views"][k] for r in rows]) for k in VIEWS},
      "matched_above_original_threshold":{k:sum(r["views"][k]>=threshold for r in rows) for k in VIEWS},
      "original_max_witness_forms":dict(Counter(" / ".join(sorted(x["witness"]["forms"])) for x in full.values())),
      "original_same_task_count":sum(r["tasks"][0]==r["tasks"][1] and r["original_full"] for r in rows),
      "priority_counts":dict(counts),"top_rank_count_per_view":n,
      "all_original_candidates_retained":all(r["priority"]!="P4" for r in queue
                                                if r["original_full"] or r["concept"] or r["translation_payload"]),
      "top_english_pairs":[{"intents":r["intents"],"cosine":r["views"]["english"]}
                           for r in sorted(rows,key=lambda r:(-r["views"]["english"],r["intents"]))[:20]],
      "confirmed_leakage_count":None,"independent_human_verification":False,"dataset_frozen":False,
      "limitations":["Matched views use the same embeddings, not independent evidence.",
          "The original threshold is a diagnostic comparison only, not calibrated for matched medians.",
          "The top 1% per view is a workload priority, not a statistical threshold or a prediction of leakage.",
          "No candidate or remaining pair is cleared by low score or priority.",
          "No inference performed; recomputation verifies supplied vectors, not their origin independently.",
          "Common instructions may inflate scores; no new stripped-text embeddings are generated."]}
    return summary,queue


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,default=OUTPUT/"report.json")
    p.add_argument("--cache-dir",type=Path,default=OUTPUT/"cache")
    p.add_argument("--out-dir",type=Path,default=OUTPUT/"triage")
    args=p.parse_args()
    try:
        cfg,views,concepts=load_plan()
        report=json.loads(args.report.read_text(encoding="utf-8"))
        matrices,lengths=load_bound_cache(cfg,views,report,args.cache_dir)
        summary,rows=analyze(cfg,views,concepts,report,matrices,lengths)
        require(digest(DATASET.read_bytes())==cfg["dataset_sha256"],"Dataset changed")
        summary["source_report_sha256"]=digest(args.report.read_bytes())
        atomic_json(args.out_dir/"summary.json",summary)
        atomic_json(args.out_dir/"review_queue.json",{"summary":summary,"pairs":rows})
        print("Verified cache and original candidate scores; no model inference performed.")
        print(json.dumps({k:summary[k] for k in ("intent_pairs","original_candidates_recomputed",
                    "original_concept_union","matched_above_original_threshold","priority_counts",
                    "all_original_candidates_retained","confirmed_leakage_count")},indent=2))
        print("Reports:",args.out_dir)
        return 0
    except (ValueError,OSError,KeyError,TypeError) as e:
        print(f"Embedding triage failed: {e}",file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
