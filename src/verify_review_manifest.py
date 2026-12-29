"""Verify private source annotations against a public correction manifest.

Read-only. This deliberately requires a one-decision-per-prompt snapshot:
duplicates and conflicting decisions are rejected instead of silently merged.
It checks provenance and reconciliation, not linguistic accuracy.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from src.review_dataset import (
    ReviewAnnotation, _decision_errors, _json_hash, _source_row, load_dataset,
)


def verify_review_manifest(dataset, manifest_path, annotation_paths):
    dataset, manifest_path = Path(dataset), Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records, fingerprint = load_dataset(dataset)
    lookup = {r["prompt_id"]: r for r in records}
    if (manifest["source_dataset"] != dataset.name
            or manifest["source_dataset_sha256"] != fingerprint):
        raise ValueError("Manifest source dataset mismatch")

    decisions = {d["prompt_id"]: d for d in manifest["source_decisions"]}
    if len(decisions) != len(manifest["source_decisions"]):
        raise ValueError("Duplicate prompt decision in manifest")
    changes = {c["prompt_id"]: c for c in manifest["changes"]}
    if len(changes) != len(manifest["changes"]):
        raise ValueError("Duplicate correction in manifest")

    annotations, ids = {}, set()
    for path in annotation_paths:
        with Path(path).open(encoding="utf-8-sig") as stream:
            for line in stream:
                if not line.strip():
                    continue
                ann = ReviewAnnotation.model_validate_json(line)
                pid = ann.prompt_id
                if ann.annotation_id in ids:
                    raise ValueError(f"Duplicate/conflicting annotation ID for {pid}")
                if pid in annotations:
                    raise ValueError(f"Duplicate/conflicting prompt decision for {pid}")
                r = lookup.get(pid)
                if (r is None or ann.dataset_fingerprint != fingerprint
                        or ann.dataset_version != dataset.stem
                        or ann.intent_id != r["intent_id"]
                        or ann.schema_version != r["schema_version"]
                        or ann.english_control_id != r.get("source_prompt_id")
                        or ann.source_row_fingerprint != _json_hash(_source_row(r, lookup))):
                    raise ValueError(f"Source binding mismatch for {pid}")
                if ann.review_type != manifest["review_type"]:
                    raise ValueError(f"Review type mismatch for {pid}")
                errors = _decision_errors(ann, r, strict_na=True)
                if errors:
                    raise ValueError(f"Incoherent source decision for {pid}: {errors}")
                annotations[pid] = ann
                ids.add(ann.annotation_id)

    if set(annotations) != set(decisions):
        raise ValueError("Annotation set does not match manifest decisions")
    if len(annotations) != manifest["annotation_count"]:
        raise ValueError("Annotation count mismatch")

    for pid, ann in annotations.items():
        decision = decisions[pid]
        if decision["source_assessment"] != ann.overall_assessment:
            raise ValueError(f"Source assessment mismatch for {pid}")
        change = changes.get(pid)
        if ann.overall_assessment == "accept":
            expected = "superseded_by_consistency_correction" if change else "accepted_unchanged"
        elif ann.overall_assessment == "uncertain":
            if not change or "uncertainty_adjudication" not in change["change_sources"]:
                raise ValueError(f"Missing uncertainty adjudication for {pid}")
            expected = "adjudicated_ai_assisted"
        elif ann.overall_assessment == "accept_with_corrections":
            if not change or "review_proposal" not in change["change_sources"]:
                raise ValueError(f"Missing reviewed correction for {pid}")
            refined = False
            for field in ("text", "reference"):
                proposed = getattr(ann, f"suggested_{field}_correction")
                if proposed is not None:
                    entry = change["fields"].get(field)
                    if not entry or entry["before"] != lookup[pid][field]:
                        raise ValueError(f"Missing proposed field correction for {pid}")
                    refined |= entry["after"] != proposed
            expected = "applied_with_refinement" if refined else "applied_as_proposed"
        else:
            raise ValueError(f"Unreconciled rejected annotation for {pid}")
        if decision["decision"] != expected:
            raise ValueError(f"Reconciliation decision mismatch for {pid}")

    by_assessment = dict(Counter(a.overall_assessment for a in annotations.values()))
    by_decision = dict(Counter(d["decision"] for d in decisions.values()))
    if (by_assessment != manifest["source_assessment_counts"]
            or by_decision != manifest["decision_counts"]):
        raise ValueError("Manifest aggregate count mismatch")
    return {
        "source_dataset_sha256": fingerprint,
        "verified_annotations": len(annotations),
        "assessment_counts": by_assessment,
        "decision_counts": by_decision,
        "review_type": manifest["review_type"],
        "independent_human_verification": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    try:
        result = verify_review_manifest(args.dataset, args.manifest, args.annotations)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
