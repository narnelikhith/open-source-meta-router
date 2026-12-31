"""Read-only quality screening of the full candidate; no freeze or approvals.

Public evidence is deterministic. Private annotation reconciliation requires
explicit input and prints aggregates only. Semantic concepts are AI-authored
screening labels, not embedding scores or proof of independence.
"""
import argparse
import ast
from collections import Counter, defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import re
import sys

from src.consolidate_dataset import ROOT, NAME, assemble, canonical_digest, digest, json_bytes, read_json, require, materialize
from src.review_dataset import (ReviewAnnotation, _decision_errors, _json_hash,
                                _source_row, _timestamp, load_dataset)
from src.validate_data import PromptRecord, count_script

DATASET = ROOT / "data/prompts" / (NAME + ".jsonl")
REVIEW = ROOT / "data/reviews"
EXPECTED_SHA = "6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406"
CONCEPTS = ROOT / "configs/intent_concept_index.json"
FINDINGS = ROOT / "configs/quality_findings.json"
PAIR_REVIEW = ROOT / "configs/semantic_pair_review.json"
V3 = ROOT / "data/prompts/multilingual_expanded_v3_candidate.jsonl"
V4 = ROOT / "data/prompts/multilingual_expanded_v4_candidate.jsonl"
V5 = ROOT / "data/prompts/multilingual_expanded_v5_candidate.jsonl"
LEDGER3 = REVIEW / "ds06_v4_corrections.manifest.json"
LEDGER4 = REVIEW / "dataset_v5_decisions.json"


def index(rows):
    result = {r["prompt_id"]: r for r in rows}
    require(len(result) == len(rows), "Duplicate prompt ID")
    return result


def groups(rows):
    result = defaultdict(list)
    for row in rows:
        result[row["intent_id"]].append(row)
    return result


def context_fingerprints(rows):
    # Strict: even a changed sibling, split, English control reference or
    # metadata invalidates group-level equivalence evidence.
    return {iid: canonical_digest(sorted(group, key=lambda r: r["prompt_id"]))
            for iid, group in groups(rows).items()}


def history_state(old, current, old_context, current_context, pid):
    if pid not in current:
        return "missing_current"
    if old[pid] != current[pid]:
        return "changed_record"
    iid = old[pid]["intent_id"]
    if old_context[iid] != current_context[iid]:
        return "changed_intent_context"
    return "identical_record_and_context"


def public_history(rows):
    current = index(rows)
    current_context = context_fingerprints(rows)
    out = []
    for path in (V3, V4, V5):
        old_rows, sha = load_dataset(path)
        old = index(old_rows)
        old_context = context_fingerprints(old_rows)
        statuses = {pid: history_state(old, current, old_context, current_context, pid)
                    for pid in old}
        entry = {"historical_dataset": path.name, "historical_sha256": sha,
                 "historical_records": len(old), "identity_counts": dict(Counter(statuses.values())),
                 "changed_or_context_changed_ids": sorted(p for p,s in statuses.items()
                                                         if s != "identical_record_and_context")}
        if path == V3:
            ledger = read_json(LEDGER3)
            require(ledger["source_dataset_sha256"] == sha and ledger["source_dataset"] == path.name,
                    "V3 ledger source mismatch")
            decisions = ledger["source_decisions"]
            require(len({d["prompt_id"] for d in decisions}) == len(decisions) == ledger["annotation_count"],
                    "Duplicate or missing historical ledger decisions")
            entry["public_ai_assisted_ledger_decisions"] = len(decisions)
            entry["ledger_assessment_by_identity"] = dict(Counter(
                d["source_assessment"] + ":" + statuses[d["prompt_id"]] for d in decisions))
            entry["unchanged_accepted_ledger_ids"] = sorted(
                d["prompt_id"] for d in decisions if d["source_assessment"] == "accept"
                and statuses[d["prompt_id"]] == "identical_record_and_context")
        if path == V4:
            ledger = read_json(LEDGER4)
            require(ledger["source_dataset_sha256"] == sha, "V4 ledger source mismatch")
            target_rows, target_sha = load_dataset(V5)
            require(ledger["candidate_dataset_sha256"] == target_sha, "V5 ledger target mismatch")
            target = index(target_rows)
            for d in ledger["decisions"]:
                pid, field = d["prompt_id"], d["field"]
                require(old[pid][field] == d["before"], "Ledger before mismatch")
                if d["decision"] == "apply":
                    require(target[pid][field] == d["after"], "Ledger after mismatch")
                else:
                    require(target[pid][field] == d["before"], "Deferred correction changed")
            entry["public_v5_correction_decisions"] = len(ledger["decisions"])
            entry["owner_reported_v4_ai_assisted_reviewed_prompts"] = 600
            entry["owner_reported_coverage_is_not_current_coverage"] = True
        out.append(entry)
    return {"dataset_sha256": EXPECTED_SHA, "total_prompts": len(rows),
            "history": out, "current_fingerprint_bound_independent_human_reviews": 0,
            "current_fingerprint_bound_ai_assisted_reviews_in_public_evidence": 0,
            "historical_evidence_is_not_current_approval": True,
            "private_annotations_required_for_full_reconciliation": True}


def reconcile_annotations(rows, snapshots, paths):
    """Verify annotations against exact source snapshots, then compare context.

    Never emit or modify annotations. Latest decision per reviewer/prompt/source
    is used; a later source revision is not assumed to supersede another one.
    """
    current = index(rows)
    current_context = context_fingerprints(rows)
    sources = {}
    for path in snapshots:
        records, sha = load_dataset(path)
        sources[(sha, path.stem)] = (index(records), context_fingerprints(records))
    latest, ids, reviewer_types = {}, {}, {}
    for path in paths:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip():
                continue
            ann = ReviewAnnotation.model_validate_json(line)
            require(ann.annotation_id not in ids or ids[ann.annotation_id] == ann,
                    "Conflicting annotation ID")
            ids[ann.annotation_id] = ann
            require(reviewer_types.setdefault(ann.reviewer_id, ann.review_type) == ann.review_type,
                    "Mixed reviewer type across snapshots")
            key = (ann.dataset_fingerprint, ann.dataset_version)
            require(key in sources, "Unknown source snapshot")
            old, _ = sources[key]
            row = old.get(ann.prompt_id)
            require(row is not None and ann.intent_id == row["intent_id"]
                    and ann.schema_version == row.get("schema_version", 1)
                    and ann.english_control_id == row.get("source_prompt_id"), "Annotation identity mismatch")
            if ann.source_row_fingerprint is not None:
                require(ann.source_row_fingerprint == _json_hash(_source_row(row, old)),
                        "Annotation fingerprint mismatch")
            k = (*key, ann.reviewer_id, ann.prompt_id)
            previous = latest.get(k)
            if previous is not None:
                require(previous.review_type == ann.review_type, "Mixed reviewer type")
                if _timestamp(previous) == _timestamp(ann):
                    require(previous == ann, "Conflicting latest annotation")
            if previous is None or _timestamp(ann) > _timestamp(previous):
                latest[k] = ann
    classifications = Counter()
    candidates = defaultdict(set)
    current_reviewed = defaultdict(set)
    effective_by_pid = defaultdict(list)
    for key,a in latest.items():
        old, old_context = sources[key[:2]]
        row = old[a.prompt_id]
        state = history_state(old, current, old_context, current_context, a.prompt_id)
        if a.source_row_fingerprint is None:
            state = "unbound"
        elif _decision_errors(a, row, strict_na=True):
            state = "incomplete_or_incoherent"
        elif a.overall_assessment != "accept":
            state = "not_accepted:" + state
        classifications[a.review_type + ":" + state] += 1
        effective_by_pid[a.prompt_id].append((a,state))
        if state == "identical_record_and_context":
            candidates[a.review_type].add(a.prompt_id)
            if a.dataset_fingerprint == EXPECTED_SHA and a.dataset_version == NAME:
                current_reviewed[a.review_type].add(a.prompt_id)
    # Dissent blocks promotion even if another reviewer has accepted.
    contested = {pid for pid, items in effective_by_pid.items()
                 if any(state.startswith("not_accepted:") or state in ("unbound", "incomplete_or_incoherent")
                        for _,state in items)}
    return {"effective_annotations": len(latest), "classification_counts": dict(classifications),
            "historical_or_current_unchanged_accept_candidates": {k: len(v-contested) for k,v in candidates.items()},
            "current_snapshot_accepted_record_bound_labels": {k: len(v-contested) for k,v in current_reviewed.items()},
            "contested_or_incomplete_prompt_count": len(contested),
            "human_independence_not_established_by_label": True,
            "historical_acceptance_not_current_approval": True}


def semantic_candidates(rows, concepts, assessments=()):
    group = groups(rows)
    labels = {r["intent_id"]: r for r in concepts}
    require(len(labels) == len(concepts) and set(group) == set(labels), "Concept index coverage mismatch")
    reviewed = {tuple(r["intents"]): r for r in assessments}
    require(len(reviewed) == len(assessments), "Duplicate pair review")
    result = []
    count = 0
    for a,b in combinations(sorted(group), 2):
        if group[a][0]["split"] == group[b][0]["split"]:
            continue
        count += 1
        shared = sorted(set(labels[a]["concepts"]) & set(labels[b]["concepts"]))
        if shared:
            result.append({"intents":[a,b], "splits":[group[a][0]["split"],group[b][0]["split"]],
                           "shared_concepts":shared, "summaries":[labels[a]["summary"],labels[b]["summary"]],
                           "status":"requires_semantic_adjudication"})
    found = {tuple(pair["intents"]) for pair in result}
    require(set(reviewed) <= found, "Reviewed pair not in cross-split candidate list")
    for pair in result:
        if tuple(pair["intents"]) in reviewed:
            pair["ai_assisted_pair_assessment"] = reviewed[tuple(pair["intents"])]
            pair["status"] = "related_family_keep_pending_final_audit"
    return {"method":"AI-authored semantic concept overlap; not lexical or embedding similarity",
            "cross_split_intent_pairs":count, "candidate_pairs":result,
            "candidate_count":len(result), "targeted_ai_assisted_pair_assessments":len(reviewed),
            "confirmed_leakage_count":None,
            "embedding_run":"not_run_model_not_available", "threshold_calibrated":False}


def embedding_candidates(rows, vectors, threshold):
    """Optional local encoder result, one vector per prompt, bound by full hash.
    Compare every cross-split prompt at cosine threshold; retain max per pair
    of intents and witness prompt IDs. Use with a pinned multilingual model.
    """
    require(vectors["dataset_sha256"] == EXPECTED_SHA, "Embedding dataset mismatch")
    require(bool(vectors["model_id"]) and bool(vectors["model_revision"]), "Missing encoder identity")
    require(0 < threshold <= 1, "Invalid cosine threshold")
    lookup = index(rows)
    v = vectors["vectors"]
    require(set(v) == set(lookup), "Embedding ID coverage mismatch")
    normalized = {}
    dimension = len(next(iter(v.values())))
    require(dimension > 0, "Empty embedding")
    for pid, vector in v.items():
        require(len(vector) == dimension and all(isinstance(x,(float,int)) and math.isfinite(x) for x in vector),
                "Invalid embedding")
        norm = math.hypot(*vector)
        require(norm > 0 and math.isfinite(norm), "Invalid vector norm")
        normalized[pid] = [x/norm for x in vector]
    # NumPy is optional for this offline extension only, not for default audit.
    import numpy as np
    pids = sorted(lookup)
    matrix = np.asarray([normalized[p] for p in pids], dtype=np.float64)
    best = {}
    for i,p in enumerate(pids):
        scores = matrix[i+1:] @ matrix[i]
        for offset in np.flatnonzero(scores >= threshold):
            q = pids[i+1+int(offset)]
            a,b = lookup[p],lookup[q]
            if a["split"] == b["split"]:
                continue
            key = tuple(sorted((a["intent_id"],b["intent_id"])))
            score = float(scores[offset])
            if key not in best or score > best[key]["cosine"]:
                best[key] = {"intents":list(key),"witness_prompt_ids":[p,q],"cosine":score,
                             "status":"requires_semantic_adjudication"}
    return {"dataset_sha256":EXPECTED_SHA,"model_id":vectors["model_id"],
            "model_revision":vectors["model_revision"],"cosine_threshold":threshold,
            "candidate_pairs":[best[k] for k in sorted(best)],"confirmed_leakage_count":None}


def numeric_tokens(text):
    return Counter(re.findall(r"\d+(?:\.\d+)?", text))


def screen(rows, concepts):
    by_intent = groups(rows)
    summaries = {r["intent_id"]:r["summary"] for r in concepts}
    report = []
    for iid, group in sorted(by_intent.items()):
        en = next(r for r in group if r["language"] == "en")
        variants = []
        for row in sorted(group,key=lambda r:r["prompt_id"]):
            PromptRecord.model_validate(row)
            flags = []
            if numeric_tokens(row["text"]) != numeric_tokens(en["text"]):
                flags.append("digit_token_difference_review_words_and_units")
            if row["task"] == "translate":
                ref, lang = row["reference"], row["target_language"]
                if lang != "en" and count_script(ref, lang) == 0:
                    flags.append("target_script_absent")
                if lang == "en" and any(count_script(ref,k) for k in ("hi","ta","te")):
                    flags.append("unexpected_indic_script_in_english_target")
            if row["task"] == "summarize":
                # Consistency only, not a general language sentence tokenizer.
                stops = lambda text: len(re.findall(r"[.!?।](?=\s|$)", text))
                if stops(row["reference"]) != stops(en["reference"]):
                    flags.append("summary_reference_sentence_boundary_difference")
            if row["task"] == "coding":
                tree = ast.parse(row["reference"])
                fn = [n.name for n in tree.body if isinstance(n,ast.FunctionDef)]
                sig = row["text"].splitlines()[1].split("(")[0]
                if fn != [sig]:
                    flags.append("reference_signature_mismatch")
            variants.append({"prompt_id":row["prompt_id"],"record_sha256":canonical_digest(row),
                             "automated_schema_valid":True,"flags":flags,
                             "grammar_naturalness":"not_fully_assessed",
                             "ambiguity":"not_fully_assessed",
                             "reference_accuracy":"not_fully_assessed",
                             "linguistic_assessment":"not_independently_verified",
                             "semantic_equivalence":"requires_review" if row["language"]!="en" else "control",
                             "transliteration_and_code_mixing":"requires_review" if row["form"] in ("romanized","codemixed") else "not_applicable"})
        report.append({"intent_id":iid,"split":en["split"],"task":en["task"],"difficulty":en["difficulty"],
                       "ai_assisted_control_summary":summaries[iid],
                       "difficulty_calibration":"not_empirically_calibrated",
                       "reference_accuracy":"existing_reference_tests_not_exhaustive" if en["task"] in ("math","coding","reasoning") else "requires_review",
                       "variants":variants})
    return report


def correction_manifest(rows, findings):
    lookup = index(rows)
    entries, seen = [],set()
    for finding in findings:
        require(finding["severity"] in ("high","medium","low","review_required"), "Invalid severity")
        require(finding["finding_id"] not in seen, "Duplicate finding ID")
        seen.add(finding["finding_id"])
        item = dict(finding)
        item["proposals"] = []
        for pid in finding["prompt_ids"]:
            require(pid in lookup,"Unknown finding prompt")
        for edit in finding.get("edits",[]):
            pid,field = edit["prompt_id"],edit["field"]
            require(pid in finding["prompt_ids"] and field in ("text","reference"), "Invalid proposal")
            row = lookup[pid]
            require(row[field] == edit["before"] and edit["after"] != edit["before"], "Stale or no-op proposal")
            item["proposals"].append({**edit,"source_record_sha256":canonical_digest(row)})
        item.pop("edits",None)
        entries.append(item)
    return {"dataset_sha256":EXPECTED_SHA,"status":"proposals_only_not_applied",
            "independent_human_verification":False,"findings":entries,
            "severity_counts":dict(Counter(f["severity"] for f in entries))}


def encode_local(rows, directory):
    """Optional locally installed multilingual encoder; no model download."""
    require(directory.is_dir(), "Encoder directory must already exist")
    import os
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from sentence_transformers import SentenceTransformer
    files = sorted(p for p in directory.rglob("*") if p.is_file())
    require(bool(files), "Empty encoder directory")
    import hashlib
    def file_digest(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream,"sha256").hexdigest()
    revision = canonical_digest([(p.relative_to(directory).as_posix(), file_digest(p))
                                 for p in files])
    model = SentenceTransformer(str(directory.resolve()), local_files_only=True,
                                trust_remote_code=False, device="cpu")
    vectors = model.encode([r["text"] for r in rows], batch_size=32,
                           convert_to_numpy=True, normalize_embeddings=True)
    return {"dataset_sha256":EXPECTED_SHA,"model_id":directory.name,
            "model_revision":revision,"vectors":{r["prompt_id"]:v.tolist() for r,v in zip(rows,vectors)}}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    p.add_argument("--private-annotations",nargs="+",type=Path)
    p.add_argument("--private-annotation-dir",action="append",type=Path,default=[])
    encoder = p.add_mutually_exclusive_group()
    encoder.add_argument("--embeddings",type=Path)
    encoder.add_argument("--encoder-dir",type=Path)
    p.add_argument("--threshold",type=float,default=0.85)
    a = p.parse_args(argv)
    try:
        raw, manifest, rows = assemble()
        require(digest(raw)==EXPECTED_SHA and DATASET.read_bytes()==raw,"Candidate mismatch")
        concepts = read_json(CONCEPTS)
        leakage = semantic_candidates(rows,concepts,read_json(PAIR_REVIEW))
        coverage = public_history(rows)
        corrections = correction_manifest(rows,read_json(FINDINGS))
        screened = screen(rows,concepts)
        report = {"dataset_sha256":EXPECTED_SHA,"source_commit_owner_confirmed":"71713ba",
                  "status":"screening_complete_final_quality_review_pending",
                  "automated_rows_screened":len(rows),"ai_assisted_control_groups_screened":len(screened),
                  "exhaustive_variant_linguistic_review_complete":False,
                  "automated_screening_flag_count":sum(len(v["flags"]) for g in screened for v in g["variants"]),
                  "independent_human_verification":False,
                  "semantic_leakage":leakage,"groups":screened,
                  "finding_severity_counts":corrections["severity_counts"]}
        outputs = {REVIEW/"full_quality_audit.json":json_bytes(report),
                   REVIEW/"full_review_coverage.json":json_bytes(coverage),
                   REVIEW/"full_correction_proposals.manifest.json":json_bytes(corrections)}
        # Ordinary JSON reports may have CRLF checked out by Git on Windows.
        pending = {}
        for path,data in outputs.items():
            if path.exists():
                require(read_json(path)==json.loads(data),f"Report mismatch: {path.name}")
            else:
                pending[path] = data
        materialize(pending,check=a.check)
        print(f"OK: {len(rows)} records screened; {len(screened)} intent controls indexed.")
        print(f"Semantic candidate pairs: {leakage['candidate_count']}; adjudication pending.")
        print("Final quality review is not complete; dataset unchanged.")
        paths = list(a.private_annotations or [])
        for directory in a.private_annotation_dir:
            require(directory.is_dir(),f"Missing annotation directory: {directory}")
            found = sorted(directory.glob("*.jsonl"))
            require(bool(found),f"No annotation JSONL files: {directory}")
            paths.extend(found)
        if paths:
            print(json.dumps(reconcile_annotations(rows,[V3,V4,V5,DATASET],paths),indent=2))
        if a.embeddings or a.encoder_dir:
            vectors = read_json(a.embeddings) if a.embeddings else encode_local(rows,a.encoder_dir)
            print(json.dumps(embedding_candidates(rows,vectors,a.threshold),indent=2))
        return 0
    except (ValueError,OSError,KeyError,TypeError,ImportError) as exc:
        print(f"Error: {exc}",file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
