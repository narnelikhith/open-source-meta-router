"""Version-bound AI-assisted semantic pair dispositions (not a freeze gate)."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys

from src.consolidate_dataset import ROOT, canonical_digest, digest, read_json, require
from src.reconcile_dataset import NAME

DATASET = ROOT / "data/prompts" / (NAME + ".jsonl")
CONFIG = ROOT / "configs/semantic_adjudication.json"
VERIFICATION = ROOT / "data/reviews/corrected_embedding_verification.json"
OUTPUT = ROOT / "data/reviews/semantic_adjudication.json"
QUEUE = ROOT / "runs/embedding_audit_corrected/review_queue.json"
RELATIONS = {"distinct_requirements", "shared_task_template", "shared_topic_or_format", "shared_skill"}
SEED = "ds06-lower-priority-v1"


def sample_lower(queue):
    """Deliberately mixed score-stratified and deterministic hash sample.
    This selection is not a representative estimator of missed leakage.
    """
    sample = {}
    for tier in ("P3", "P4"):
        rows = [r for r in queue if r["priority"] == tier]
        highest = sorted(rows, key=lambda r: (-r["views"]["english"], r["intents"]))[:8]
        rest = [r for r in rows if r not in highest]
        def key(r):
            return (digest((SEED + "|" + "|".join(r["intents"])).encode("utf-8")), r["intents"])
        sample.update({tuple(r["intents"]): "highest_english_score" for r in highest})
        for same in (True, False):
            group = [r for r in rest if (r["tasks"][0] == r["tasks"][1]) == same]
            selected = sorted(group, key=key)[:6]
            require(len(selected) == 6, "Insufficient lower-priority stratum")
            sample.update({tuple(r["intents"]): "hash_same_task" if same else "hash_different_task"
                           for r in selected})
    require(len(sample) == 40, "Unexpected lower-priority sample size")
    return sample


def validate_decisions(config, selected, controls):
    """Validate authored decisions against the exact selected universe."""
    authored = config["reviewed_pairs"]
    decisions = {tuple(r["intents"]): r for r in authored}
    require(len(decisions) == len(authored) == len(selected)
            and set(decisions) == selected, "Missing, duplicate or unexpected reviewed pair")
    req = config["control_requirements"]
    require(set(req) == {i for k in selected for i in k}, "Control coverage mismatch")
    for i, v in req.items():
        require(v["control_sha256"] == canonical_digest(controls[i])
                and v["requirement"].strip(), "Stale or empty control requirement")
    return decisions, req


def build(queue, config, rows, evidence, dataset_sha, queue_sha):
    require(dataset_sha == config["dataset_sha256"] == evidence["dataset_sha256"],
            "Dataset snapshot mismatch")
    require(queue_sha == evidence["corrected_report_file_sha256"]["review_queue"],
            "Corrected queue file checksum mismatch")
    require(queue["summary"]["dataset_sha256"] == dataset_sha
            and queue["summary"]["matrix_sha256"] == evidence["matrix_sha256"],
            "Corrected queue metadata mismatch")
    require(config["review_type"] == "ai_assisted"
            and config["independent_human_verification"] is False,
            "Review provenance mismatch")
    groups = {}
    for r in rows:
        groups.setdefault(r["intent_id"], []).append(r)
    groups = {k: sorted(v, key=lambda r: r["prompt_id"]) for k, v in groups.items()}
    require(len(rows) == 1500 and len(groups) == 150
            and len({r["prompt_id"] for r in rows}) == 1500
            and all(len(v) == 10 and len({r["split"] for r in v}) == 1
                    for v in groups.values()), "Incomplete intent matrix")
    controls = {k: next(r for r in v if r["language"] == "en") for k, v in groups.items()}
    fingerprints = {k: canonical_digest(v) for k, v in groups.items()}
    qp = queue["pairs"]
    qindex = {tuple(x["intents"]): x for x in qp}
    universe = {(a,b) for a,b in combinations(sorted(groups),2)
                if controls[a]["split"] != controls[b]["split"]}
    require(len(qp) == len(qindex) == 6408 and set(qindex) == universe,
            "Queue pair universe mismatch")
    require(dict(Counter(x["priority"] for x in qp)) == evidence["priority_counts"],
            "Priority category mismatch")
    priority = {k for k,v in qindex.items() if v["priority"] in ("P1", "P2")}
    require(len(priority) == 414, "Incorrect number of priority pairs")
    sample = sample_lower(qp)
    selected = priority | set(sample)
    require(len(selected) == 454, "Unexpected selected pair count")
    decisions, req = validate_decisions(config, selected, controls)
    notes = []
    for key in sorted(selected):
        p, d = qindex[key], decisions[key]
        require(p["splits"] == [controls[i]["split"] for i in key]
                and p["tasks"] == [controls[i]["task"] for i in key],
                "Queue task/split mismatch")
        relation = d["relationship"]
        require(relation in RELATIONS, "Unsupported relationship")
        require(type(d.get("skill_family_risk", False)) is bool,
                "Invalid skill risk flag")
        variant = "variant_observation" in d
        require(variant == ("variant_group_sha256" in d), "Incomplete variant note")
        if variant:
            require(d["variant_group_sha256"] == [fingerprints[i] for i in key]
                    and d["variant_observation"].strip(), "Stale or empty variant note")
        if d.get("skill_family_risk", False):
            require(relation == "shared_skill" and d.get("comparison_note", "").strip(),
                    "Skill-family risk needs explicit rationale")
        relation_evidence = {
            "distinct_requirements": "The described requirements differ beyond topic or surface wording.",
            "shared_task_template": "The common instruction template does not give the same substantive payload or function requirement.",
            "shared_topic_or_format": "The prompts share a topic, format or procedural theme, but request different content, constraints or outputs.",
            "shared_skill": "The prompts share a computational or reasoning primitive, but the required result, constraints or algorithm differ."
        }[relation]
        notes.append({
            "intents": list(key), "priority": p["priority"], "splits": p["splits"], "tasks": p["tasks"],
            "selection": "all_priority_pairs" if key in priority else sample[key],
            "control_requirements": [req[i]["requirement"] for i in key],
            "control_sha256": [req[i]["control_sha256"] for i in key],
            "intent_context_sha256": [fingerprints[i] for i in key],
            "control_reference_sha256": [canonical_digest(controls[i]["reference"]) for i in key],
            "relationship": relation,
            "control_disposition": "distinct_controls" if relation == "distinct_requirements"
                                   else "related_distinct_controls",
            "comparison_note": d.get("comparison_note", relation_evidence),
            "skill_family_risk": d.get("skill_family_risk", False),
            "screening_evidence": {"english_cosine": p["views"]["english"],
                "max_full_cosine": p["max_full_score"], "max_payload_cosine": p["max_payload_score"],
                "historical_concept_candidate": p["concept"], "payload_candidate": p["translation_payload"]},
            "variant_scope": "targeted_all_ten_forms_per_intent" if variant else "not_newly_reviewed",
            "variant_observation": d.get("variant_observation"),
            "leakage_verdict": "unadjudicated",
        })
    # Deferred wording is explicitly preserved rather than silently "fixed".
    findings = {x["finding_id"]: x for x in read_json(ROOT / "configs/quality_findings.json")}
    row_index = {x["prompt_id"]: x for x in rows}
    followup = config["deferred_linguistic_followup"]
    require(len(followup) == 4 and {x["finding_id"] for x in followup} ==
            {"QA003", "QA004", "QA005", "QA006"}, "Missing deferred finding")
    for note in followup:
        require(note["prompt_ids"] == findings[note["finding_id"]]["prompt_ids"]
                and note["record_sha256"] == [canonical_digest(row_index[i]) for i in note["prompt_ids"]]
                and note["status"] == "deferred_no_edit" and note["assessment"].strip(),
                "Deferred finding changed or unbound")
    variant_ids = {i for r in notes if r["variant_observation"] for i in r["intents"]}
    counts = Counter(r["relationship"] for r in notes)
    priority_notes = [r for r in notes if r["priority"] in ("P1", "P2")]
    lower_notes = [r for r in notes if r["priority"] in ("P3", "P4")]
    return {
        "dataset_sha256": dataset_sha, "queue_file_sha256": queue_sha,
        "adjudication_config_sha256": canonical_digest(config),
        "scope": "AI-assisted current English-control requirements comparison, including source/reference meanings for translation; targeted multilingual observations only. Counts are not confirmed leakage statistics.",
        "review_type": "ai_assisted", "independent_human_verification": False,
        "policy": "Duplicated content means substantially the same required answer/intent across splits, not merely a common task header, topic, subroutine or reasoning skill. Shared-family dependence is reported separately and prevents claims of generalization to unseen skill families. No final pair is cleared without the remaining quality and leakage gates.",
        "priority_pair_count": len(priority_notes), "lower_priority_sample_count": len(lower_notes),
        "lower_priority_sample_design": {"seed": SEED, "per_tier": "8 highest English cosine, then 6 same-task and 6 different-task pairs in ascending salted SHA-256 order", "representative_rate_estimate": False},
        "reviewed_control_count": len(req),
        "relationship_counts": dict(counts),
        "priority_relationship_counts": dict(Counter(r["relationship"] for r in priority_notes)),
        "lower_sample_relationship_counts": dict(Counter(r["relationship"] for r in lower_notes)),
        "control_comparisons": len(notes),
        "priority_pairs_with_targeted_variant_observation": sum(bool(r["variant_observation"]) for r in priority_notes),
        "priority_pairs_without_new_variant_observation": sum(not r["variant_observation"] for r in priority_notes),
        "targeted_variant_intent_count": len(variant_ids),
        "targeted_variant_record_count": sum(len(groups[i]) for i in variant_ids),
        "skill_family_risk_count": sum(r["skill_family_risk"] for r in notes),
        "priority_skill_family_risk_count": sum(r["skill_family_risk"] for r in priority_notes),
        "unreviewed_cross_split_control_pairs": len(qp)-len(notes),
        "deferred_linguistic_followup": followup,
        "confirmed_leakage_count": None, "dataset_frozen": False,
        "limitations": ["Control requirements were inspected with AI assistance; the evidence rows join the two authored requirement summaries and any targeted note. No 100-way variant cross-product review per pair is claimed.",
                        "A related distinct control disposition does not prove all sibling translations match the control, or that no unreviewed pair leaks.",
                        "Targeted variant notes concern distinguishing semantic constraints, not complete naturalness/linguistic approval.",
                        "The 40 lower-priority comparisons are a targeted diagnostic sample; no population leakage-rate inference is justified.",
                        "The selected related-skill risks are examples, not exhaustive skill-family clustering.",
                        "Historical provenance and all original datasets remain unchanged; all final leakage verdicts remain unadjudicated."],
        "pairs": notes
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--queue", type=Path, default=QUEUE)
    p.add_argument("--check", action="store_true", help="Verify stored report (read-only default)")
    args = p.parse_args()
    try:
        raw = DATASET.read_bytes()
        from src.consolidate_dataset import parse
        rows = [parse(line) for line in raw.decode("utf-8").splitlines()]
        report = build(read_json(args.queue), read_json(CONFIG), rows, read_json(VERIFICATION),
                       digest(raw), digest(args.queue.read_bytes()))
        require(read_json(OUTPUT) == report, "Stored adjudication differs from reproducible report")
        require(DATASET.read_bytes() == raw, "Dataset changed")
        print(f"OK: {report['priority_pair_count']} priority + {report['lower_priority_sample_count']} lower-priority control comparisons.")
        print(f"Targeted variant observations: {report['priority_pairs_with_targeted_variant_observation']} priority pairs, "
              f"{report['targeted_variant_record_count']} unique records.")
        print(f"Skill-family risks: {report['skill_family_risk_count']}; final leakage verdicts remain unadjudicated.")
        print("No dataset changes, independent human verification or freeze.")
        return 0
    except (ValueError, OSError, KeyError, TypeError, StopIteration) as exc:
        print(f"Semantic adjudication check failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
