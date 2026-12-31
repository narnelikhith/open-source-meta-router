"""Build a reviewed correction candidate without modifying its parent.

Run python -m src.reconcile_dataset --check --audit to verify published outputs.
Decisions are AI-assisted and do not authorize freezing or model evaluation.
"""
import argparse
from collections import Counter
from pathlib import Path
import sys
import tempfile

from src.consolidate_dataset import (
    ROOT, CONFIG, ALLOCATION, EXPECTED, canonical_digest, digest, parse,
    read_json, require, json_bytes, counts, verify_groups, materialize, check_audit,
)
from src.expand_dataset import validate_allocation
from src.validate_data import validate
from src.audit_dataset import audit_records
from src.audit_translation import audit_translation_content

PARENT = "multilingual_full_candidate"
NAME = "multilingual_corrected_candidate"
PARENT_SHA = "6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406"
PROPOSALS = "data/reviews/full_correction_proposals.manifest.json"
DECISIONS = "data/reviews/full_correction_decisions.manifest.json"
AUDIT = "data/reviews/corrected_dataset_audit.json"
ALLOWED = {"applied_as_proposed", "applied_with_refinement", "deferred",
           "open_protocol", "not_an_error"}


def reconcile(raw, proposals, ledger):
    """Return LF JSONL, rows, manifest. Verify source values and all decisions."""
    require(digest(raw) == PARENT_SHA == proposals["dataset_sha256"] == ledger["dataset_sha256"],
            "Parent snapshot mismatch")
    require(ledger["version"] == 1 and ledger["proposal_manifest_sha256"] == canonical_digest(proposals),
            "Proposal manifest mismatch")
    require(ledger["review_type"] == "ai_assisted" and ledger["independent_human_verification"] is False,
            "Invalid review provenance")
    require(raw.endswith(b"\n") and b"\r" not in raw, "Expected LF JSONL")
    lines = raw.decode("utf-8").split("\n")[:-1]
    parent_rows = [parse(line) for line in lines]
    parents = {r["prompt_id"]: r for r in parent_rows}
    require(len(parents) == len(parent_rows) == 1500, "Parent ID/count mismatch")
    findings = {f["finding_id"]: f for f in proposals["findings"]}
    decisions = {d["finding_id"]: d for d in ledger["decisions"]}
    require(len(findings) == len(proposals["findings"]) == len(decisions) == len(ledger["decisions"])
            and set(findings) == set(decisions), "Missing or duplicate finding decision")
    rows = {pid: dict(r) for pid, r in parents.items()}
    touched, source_keys = set(), set()
    applied, deferred = 0, 0
    for fid, f in findings.items():
        d = decisions[fid]
        status = d["decision"]
        require(status in ALLOWED and d["reason"].strip(), "Invalid finding decision")
        ps = {}
        for p in f["proposals"]:
            key = (p["prompt_id"], p["field"])
            require(key not in source_keys, "Conflicting source proposal")
            source_keys.add(key)
            require(p["prompt_id"] in f["prompt_ids"], "Proposal outside finding")
            parent = parents[key[0]]
            require(key[1] in ("text", "reference") and parent[key[1]] == p["before"]
                    and canonical_digest(parent) == p["source_record_sha256"],
                    "Stale source proposal")
            ps[key] = p
        require(d["original_proposal_count"] == len(ps), "Proposal count mismatch")
        if not status.startswith("applied_"):
            require(not d["changes"], "Non-applied finding has changes")
            deferred += len(ps)
            continue
        require(ps, "Applied finding without proposals")
        consumed = set()
        for c in d["changes"]:
            pid, field = c["prompt_id"], c["field"]
            key = (pid, field)
            require(pid in f["prompt_ids"] and field in ("text", "reference")
                    and key not in touched, "Unexpected or conflicting correction")
            before = parents[pid]
            require(canonical_digest(before) == c["source_record_sha256"] and before[field] == c["before"],
                    "Stale correction source")
            require(isinstance(c["after"], str) and c["after"].strip()
                    and c["after"] != c["before"], "Empty/no-op correction")
            if key in ps:
                require(c["proposal_after"] == ps[key]["after"], "Proposal alternative mismatch")
                if status == "applied_as_proposed":
                    require(c["after"] == ps[key]["after"], "Exact proposal differs")
                consumed.add(key)
            else:
                require(status == "applied_with_refinement" and c["proposal_after"] is None
                        and pid in {p for p,_ in ps}, "Unjustified companion correction")
            rows[pid][field] = c["after"]
            touched.add(key)
        require(consumed == set(ps), "Unaccounted applied proposal")
        applied += len(consumed)
    changed = {pid for pid, field in touched}
    result = [rows[r["prompt_id"]] for r in parent_rows]
    require(counts(result) == EXPECTED, "Unexpected metadata changes")
    revised = ("\n".join(
        json_bytes_inline(row) if row["prompt_id"] in changed else line
        for line,row in zip(lines,result)) + "\n").encode("utf-8")
    affected = {rows[pid]["intent_id"] for pid in changed}
    context_ids = sorted(row["prompt_id"] for row in result if row["intent_id"] in affected)
    manifest = {
        "manifest_version": 1, "dataset_version": NAME, "dataset_file": NAME+".jsonl",
        "parent_dataset": PARENT+".jsonl", "parent_dataset_sha256": PARENT_SHA,
        "owner_confirmed_source_commit": "ab373b7",
        "dataset_sha256": digest(revised), "status": "candidate_unfrozen",
        "proposal_manifest_sha256": canonical_digest(proposals),
        "decision_manifest_sha256": canonical_digest(ledger),
        "prompt_count": len(result), "intent_count": len({r["intent_id"] for r in result}),
        "original_proposals_applied_or_refined": applied, "original_proposals_deferred": deferred,
        "changed_fields": len(touched), "changed_field_counts": dict(Counter(f for _,f in touched)),
        "changed_record_ids": sorted(changed), "changed_intent_ids": sorted(affected),
        "changed_intent_context_record_ids": context_ids,
        "unchanged_record_and_context_count": len(result) - len(context_ids),
        "identical_records_not_identical_context_count": len(context_ids)-len(changed),
        "record_fingerprints": {pid: {"before": canonical_digest(parents[pid]),
                                      "after": canonical_digest(rows[pid])} for pid in sorted(changed)},
        "embedding_evidence_parent_only": True, "new_embedding_screen_required": True,
        "independent_human_verification": False,
        "current_review_approval_not_inherited": True, "final_quality_audit_complete": False,
        **{f+"_counts":v for f,v in counts(result).items()},
    }
    return revised, result, manifest


def json_bytes_inline(row):
    import json
    return json.dumps(row, ensure_ascii=False, allow_nan=False)


def build(root=ROOT):
    parent = root/"data/prompts"/(PARENT+".jsonl")
    raw = parent.read_bytes()
    revised, rows, manifest = reconcile(raw, read_json(root/PROPOSALS), read_json(root/DECISIONS))
    allocation = validate_allocation(read_json(root/ALLOCATION), read_json(root/CONFIG))
    verify_groups(rows, allocation)
    with tempfile.TemporaryDirectory(prefix="correction_check_") as d:
        path = Path(d)/"candidate.jsonl"
        path.write_bytes(revised)
        n, errors = validate(path, full_matrix=True)
        require(n == 1500 and not errors, f"Corrected candidate invalid: {errors}")
    require(parent.read_bytes() == raw, "Parent was modified")
    return revised, rows, manifest


def build_audit(rows, manifest):
    report = audit_records(rows)
    report.update(dataset_file=manifest["dataset_file"], dataset_sha256=manifest["dataset_sha256"],
                  parent_dataset_sha256=PARENT_SHA, translation_content_audit=audit_translation_content(rows),
                  semantic_leakage_adjudication_complete=False)
    check_audit(report)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--audit", action="store_true")
    p.add_argument("--output-dir", type=Path, default=ROOT/"data/prompts")
    args = p.parse_args(argv)
    try:
        raw, rows, manifest = build()
        outputs = {args.output_dir/(NAME+".jsonl"):raw,
                   args.output_dir/(NAME+".manifest.json"):json_bytes(manifest)}
        if args.audit:
            report = build_audit(rows,manifest)
            path = ROOT/AUDIT if args.output_dir.resolve() == (ROOT/"data/prompts").resolve() else args.output_dir/Path(AUDIT).name
            if path.exists():
                require(read_json(path)==report, "Corrected audit mismatch")
            else:
                outputs[path] = json_bytes(report)
        materialize(outputs, check=args.check)
        print(f"OK: {len(rows)} prompts, {manifest['intent_count']} intents; {len(manifest['changed_record_ids'])} changed records, {manifest['changed_fields']} changed fields.")
        print(f"Dataset SHA-256: {manifest['dataset_sha256']}")
        if args.audit:
            print(f"Lexical audit: {report['cross_split_pairs']} prompt pairs, {report['translation_content_audit']['cross_split_pairs']} payload pairs; zero findings.")
        print("Parent unchanged; independent review and renewed semantic screening pending; not frozen.")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Error: {e}",file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
