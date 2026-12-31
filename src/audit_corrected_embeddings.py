"""Audit the corrected candidate using verified parent vectors and ten new texts.

The parent audit, dataset, report and cache are read-only. No result is a
leakage verdict, linguistic approval or permission to freeze the benchmark.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import shutil
import sys
import tempfile

import numpy as np

from src import audit_embeddings as a
from src import triage_embeddings as t
from src.consolidate_dataset import ROOT, canonical_digest, digest, read_json, require
from src.reconcile_dataset import NAME, PARENT_SHA, build as rebuild_corrected

DATASET = ROOT / "data/prompts" / (NAME + ".jsonl")
MANIFEST = DATASET.with_suffix(".manifest.json")
EXPECTED_SHA = "a16c65781bb4d9e6b5a0ba893fe326b1c4573b27cc05ad803a26ee22691c9849"
SUMMARY = ROOT / "data/reviews/embedding_triage_summary.json"
PRIORITY_SCREEN = ROOT / "data/reviews/priority_control_screen.json"
OUTPUT = ROOT / "runs/embedding_audit_corrected"
PARENT_COUNT = {"full": 1500, "instruction": 200, "payload": 40}
EXPECTED_CHANGED = {"full": 10, "instruction": 0, "payload": 0}


def changed_indices(old, new):
    """Require identical IDs/order and metadata; reuse only identical texts."""
    require(len(old) == len(new), "View size changed")
    require(len({x["id"] for x in old}) == len(old), "Duplicate view ID")
    changed = []
    for i, (before, after) in enumerate(zip(old, new)):
        require({k:v for k,v in before.items() if k != "text"} ==
                {k:v for k,v in after.items() if k != "text"},
                "View ID, ordering or metadata changed")
        if before["text"] != after["text"]:
            changed.append(i)
    return changed


def plan():
    parent_cfg, parent_views, concepts = a.load_plan()
    revised, rows, manifest = rebuild_corrected()
    require(revised == DATASET.read_bytes() and manifest == read_json(MANIFEST),
            "Corrected candidate or manifest differs from deterministic rebuild")
    require(digest(revised) == EXPECTED_SHA, "Unexpected corrected dataset")
    views = a.build_views(rows)
    require({k:len(v) for k,v in views.items()} == PARENT_COUNT, "Unexpected view counts")
    changes = {k:changed_indices(parent_views[k], items) for k,items in views.items()}
    require({k:len(v) for k,v in changes.items()} == EXPECTED_CHANGED, "Unexpected changed inputs")
    require({views["full"][i]["intent_id"] for i in changes["full"]} == {"INT142"},
            "Unexpected changed text intent")
    cfg = {**parent_cfg, "dataset_sha256":EXPECTED_SHA,
           "source_commit_owner_confirmed":"8206d5a", "parent_dataset_sha256":PARENT_SHA,
           "concept_baseline_scope":"historical parent candidate only",
           "parent_configuration_sha256":canonical_digest(parent_cfg),
           "correction_manifest_sha256":canonical_digest(manifest)}
    for name in ("full","payload"):
        a.validate_anchors(views[name], cfg["calibration"][name])
    return parent_cfg, parent_views, cfg, views, concepts, changes, manifest


def checked_parent(parent_cfg, parent_views, concepts, report_path, cache_dir):
    raw = report_path.read_bytes()
    public = read_json(SUMMARY)
    require(digest(raw) == public["source_report_sha256"] and public["dataset_sha256"] == PARENT_SHA,
            "Parent report differs from the reviewed original; restore the original report")
    report = json.loads(raw)
    # Original source was checked out as CRLF on Windows; allow the exact same
    # code in LF or CRLF, not a modified encoder implementation.
    lf = Path(a.__file__).read_bytes().replace(b"\r\n", b"\n")
    require(report["encoder"]["implementation_sha256"] in
            {digest(lf),digest(lf.replace(b"\n",b"\r\n"))},
            "Parent encoder source mismatch")
    matrices, lengths = t.load_bound_cache(parent_cfg, parent_views, report, cache_dir)
    require({k:a.matrix_digest(matrices[k],lengths[k]) for k in parent_views} == public["matrix_sha256"],
            "Parent vector hashes differ from reviewed snapshot")
    summary, queue = t.analyze(parent_cfg,parent_views,concepts,report,matrices,lengths)
    for k in ("priority_counts","intent_pairs","original_candidates_recomputed","original_concept_union"):
        require(summary[k]==public[k], "Parent triage summary mismatch")
    return report, matrices, lengths, summary, queue


def compatible_runtime(identity, versions, hashes, python, os_platform):
    """Fail closed on different runtime or any model/tokenizer file."""
    require(identity["runtime_versions"] == versions, "Runtime dependency versions differ from parent")
    require(identity["model_file_sha256"] == hashes, "Model/tokenizer bytes differ from parent")
    require(identity["python"] == python and identity["platform"] == os_platform,
            "Python or OS platform differs from parent; cannot reuse vectors with this run")


def update_view(old_items, new_items, old_vectors, old_lengths, dimension, encode):
    """Copy verified old rows; encode only texts that differ. Never mutate parent."""
    changes = changed_indices(old_items,new_items)
    a.validate_vectors(old_vectors,old_lengths,len(old_items),dimension)
    vectors, lengths = old_vectors.copy(), old_lengths.copy()
    if changes:
        v,n = encode([new_items[i]["text"] for i in changes])
        a.validate_vectors(v,n,len(changes),dimension)
        vectors[changes],lengths[changes] = v,n
    a.validate_vectors(vectors,lengths,len(new_items),dimension)
    return vectors,lengths,changes


def pair_index(rows):
    result={tuple(r["intents"]):r for r in rows}
    require(len(result)==len(rows),"Duplicate intent pair")
    return result


def compare_queues(old_summary, old_queue, new_summary, new_queue, manifest):
    old,new=pair_index(old_queue),pair_index(new_queue)
    require(set(old)==set(new),"Cross-split pair universe changed")
    affected=set(manifest["changed_intent_ids"])
    parent_t=old_summary["original_threshold_diagnostic_only"]
    new_t=new_summary["original_threshold_diagnostic_only"]
    rows=[]
    for key in sorted(old):
        p,q=old[key],new[key]
        require(p["splits"]==q["splits"] and p["tasks"]==q["tasks"],"Pair metadata changed")
        require(p["translation_payload"]==q["translation_payload"] and p["concept"]==q["concept"],
                "Unchanged translation/concept baseline changed")
        require(p["max_payload_score"]==q["max_payload_score"] or
                (p["max_payload_score"] is not None and q["max_payload_score"] is not None
                 and t.close(p["max_payload_score"],q["max_payload_score"])), "Payload similarity changed")
        # Reference-only INT023 changes context, but not the encoded input.
        text_changed = "INT142" in key
        if not text_changed:
            require(t.close(p["max_full_score"],q["max_full_score"]) and
                    all(t.close(p["matched_scores"][k],q["matched_scores"][k]) for k in p["matched_scores"]),
                    "Unexpected score change on unchanged input")
        rows.append({"intents":list(key),"context_changed":bool(affected & set(key)),
          "encoded_text_changed":text_changed,
          "parent_priority":p["priority"],"corrected_priority":q["priority"],
          "parent_max_full":p["max_full_score"],"corrected_max_full":q["max_full_score"],
          "max_full_delta":q["max_full_score"]-p["max_full_score"],
          "parent_english":p["views"]["english"],"corrected_english":q["views"]["english"],
          "parent_full_candidate":p["original_full"],"corrected_full_candidate":q["original_full"],
          "parent_cutoff_before":p["max_full_score"]>=parent_t,
          "parent_cutoff_after":q["max_full_score"]>=parent_t,
          "parent_concept_candidate":p["concept"],"translation_payload_candidate":p["translation_payload"],
          "parent_priority_retained_for_review":p["priority"] in ("P1","P2"),
          "leakage_verdict":"unadjudicated"})
    def changes(before,after):
        return {"added":[r["intents"] for r in rows if not r[before] and r[after]],
                "removed":[r["intents"] for r in rows if r[before] and not r[after]],
                "before_count":sum(r[before] for r in rows),"after_count":sum(r[after] for r in rows)}
    prior=[r for r in rows if r["parent_priority_retained_for_review"] and r["context_changed"]]
    return {"parent_dataset_sha256":PARENT_SHA,"dataset_sha256":manifest["dataset_sha256"],
            "pair_count":len(rows),"parent_threshold":parent_t,"corrected_threshold":new_t,
            "fixed_parent_threshold_changes":changes("parent_cutoff_before","parent_cutoff_after"),
            "recalibrated_candidate_changes":changes("parent_full_candidate","corrected_full_candidate"),
            "parent_priority_counts":old_summary["priority_counts"],
            "corrected_priority_counts":new_summary["priority_counts"],
            "priority_transitions":dict(Counter(r["parent_priority"]+" → "+r["corrected_priority"] for r in rows)),
            "parent_priority_context_pairs":prior,
            "parent_priority_context_count":len(prior),
            "all_pairs":rows,"confirmed_leakage_count":None,"dataset_frozen":False,
            "independent_human_verification":False,
            "limitations":["Fixed parent threshold separates score changes from cutoff changes.",
                           "Recalibration uses the same provisional development anchors; no new independent labels.",
                           "Unchanged vectors reused; new batch padding can introduce numerical roundoff.",
                           "Reference-only changes are not observable in full prompt embeddings.",
                           "Candidate removals and lower priority never clear leakage or linguistic review."]}


def run(args):
    parent_cfg,pviews,cfg,views,concepts,changes,manifest=plan()
    report,mats,lens,psummary,pqueue=checked_parent(parent_cfg,pviews,concepts,args.parent_report,args.parent_cache_dir)
    context_pairs=read_json(PRIORITY_SCREEN)
    expected_pairs={tuple(p["intents"]) for p in context_pairs["pairs"] if p["context_changed_in_revised_candidate"]}
    actual_pairs={tuple(p["intents"]) for p in pqueue if p["priority"] in ("P1","P2")
                  and set(p["intents"]) & set(manifest["changed_intent_ids"])}
    require(expected_pairs==actual_pairs and len(actual_pairs)==13,"Historical affected priority pairs mismatch")
    print("Parent cache and revised snapshot verified.",flush=True)
    print("Expected reuse: 1490 full prompts + 200 instructions + 40 payloads; encode 10 full prompts.",flush=True)
    if args.check:
        print("Check only: no model loaded, no vectors generated, no writes.")
        return
    # Never overwrite old or previously published results. Sibling temporary
    # directory is renamed only after the entire analysis succeeds.
    output=OUTPUT
    require(not output.exists(),"Corrected output already exists; preserve it before another run")
    versions=a.runtime_versions()
    path,hashes=a.model_snapshot(cfg,download=False)
    compatible_runtime(report["encoder"],versions,hashes,sys.version,platform.platform())
    encoder=a.CPUEncoder(path,cfg)
    identity={**report["encoder"],"dataset_sha256":EXPECTED_SHA,
              "parent_dataset_sha256":PARENT_SHA,
              "parent_report_sha256":digest(args.parent_report.read_bytes()),
              "incremental_driver_sha256":digest(Path(__file__).read_bytes())}
    new_mats,new_lens,cache,provenance={},{},{},{}
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=output.parent,prefix=".corrected_embedding_"))
    try:
        (tmp/"cache").mkdir()
        for name,items in views.items():
            vectors,lengths,changed=update_view(pviews[name],items,mats[name],lens[name],cfg["dimension"],encoder)
            require(changed==changes[name],"Unexpected incremental re-encoding")
            new_mats[name],new_lens[name]=vectors,lengths
            key=a.cache_key(name,items,identity)
            sha=a.matrix_digest(vectors,lengths)
            np.savez_compressed(tmp/"cache"/f"{name}-{key}.npz",key=key,
                ids=np.array([x["id"] for x in items]),vectors=vectors,lengths=lengths,matrix_sha256=sha)
            cache[name]={"key":key,"count":len(items),"matrix_sha256":sha,
                         "truncated_ids":[x["id"] for x,n in zip(items,lengths) if n>cfg["max_length"]],
                         "token_lengths":a.describe(lengths)}
            provenance[name]={"reused_count":len(items)-len(changed),"encoded_count":len(changed),
                              "encoded_ids":[items[i]["id"] for i in changed],
                              "parent_matrix_sha256":report["cache"][name]["matrix_sha256"]}
        revised_report=a.analyse(cfg,views,concepts,new_mats,new_lens)
        revised_report.update(dataset_sha256=EXPECTED_SHA,source_commit_owner_confirmed=cfg["source_commit_owner_confirmed"],
            encoder=identity,configuration_sha256=canonical_digest(cfg),cache=cache,
            concept_report_sha256=cfg["concept_report_sha256"],concept_baseline_scope=cfg["concept_baseline_scope"],
            incremental_provenance=provenance,
            limitations=["Similarity is not a leakage verdict or linguistic approval.",
                         "Provisional AI-assisted calibration anchors are not independent evaluation.",
                         "Parent concept candidates are historical, not a newly generated concept audit.",
                         "Reference-only changes do not change the embedded input.",
                         "Romanized/code-mixed quality and truncation remain limitations.",
                         "Ten new inputs encoded locally; 1730 verified parent vectors reused.",
                         "No dataset modification, independent human verification or freeze."])
        a.atomic_json(tmp/"configuration.json",cfg)
        a.atomic_json(tmp/"report.json",revised_report)
        # Verify the serialized caches before deriving new triage artifacts.
        verified_mats,verified_lens=t.load_bound_cache(cfg,views,revised_report,tmp/"cache")
        summary,queue=t.analyze(cfg,views,concepts,revised_report,verified_mats,verified_lens)
        summary["source_report_sha256"]=digest((tmp/"report.json").read_bytes())
        summary["parent_source_report_sha256"]=identity["parent_report_sha256"]
        summary["concept_baseline_scope"]=cfg["concept_baseline_scope"]
        summary["incremental_provenance"]=provenance
        summary["limitations"] = [x for x in summary["limitations"] if not x.startswith("No inference performed;")]
        summary["limitations"].extend([
            "Triage recomputes scores from verified mixed-provenance vectors.",
            "Ten new inputs encoded locally; all other vectors are verified parent copies.",
            "Fields named original refer to the corrected input report in this triage summary."])
        comparison=compare_queues(psummary,pqueue,summary,queue,manifest)
        require({tuple(x["intents"]) for x in comparison["parent_priority_context_pairs"]}==expected_pairs,
                "Affected priority pair coverage mismatch")
        a.atomic_json(tmp/"summary.json",summary)
        a.atomic_json(tmp/"review_queue.json",{"summary":summary,"pairs":queue})
        a.atomic_json(tmp/"comparison.json",comparison)
        require(digest(DATASET.read_bytes())==EXPECTED_SHA and digest(a.DATASET.read_bytes())==PARENT_SHA,
                "Dataset changed during run")
        require(not output.exists(),"Corrected output appeared during run")
        tmp.rename(output)
        print("Corrected screening finished; 10 inputs encoded, 1730 reused.")
        print(json.dumps({"dataset_sha256":EXPECTED_SHA,"full_candidates":revised_report["views"]["full"]["cross_split"]["candidate_count"],
            "payload_candidates":revised_report["views"]["payload"]["cross_split"]["candidate_count"],
            "priority_counts":summary["priority_counts"],"affected_parent_priority_pairs":len(expected_pairs),
            "confirmed_leakage_count":None},indent=2))
        print("Reports:",output)
    finally:
        if tmp.exists(): shutil.rmtree(tmp)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true",help="Verify snapshots, cache and change plan without inference")
    mode.add_argument("--run",action="store_true",help="Encode revised texts and publish a separate corrected report")
    p.add_argument("--parent-report",type=Path,default=a.OUTPUT/"report.json")
    p.add_argument("--parent-cache-dir",type=Path,default=a.OUTPUT/"cache")
    args=p.parse_args()
    try:
        run(args)
        return 0
    except (OSError,ValueError,KeyError,TypeError,ImportError,RuntimeError) as exc:
        print(f"Corrected embedding audit failed: {exc}",file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
