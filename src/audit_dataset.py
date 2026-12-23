
"""Audit datasets for potential cross-split leakage."""

import argparse
import hashlib
import json
from collections import defaultdict
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path

from src.text_normalization import normalize_text


def audit_records(records, threshold=0.90):
    if not 0 < threshold <= 1:
        raise ValueError("Threshold must be between 0 and 1")

    if not records:
        raise ValueError('Cannot audit an empty dataset')

    required = ('intent_id', 'prompt_id', 'text', 'language', 'form', 'split')
    for index, row in enumerate(records, 1):
        if not isinstance(row, dict):
            raise ValueError(f'Record {index}: expected an object')
        for field in required:
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f'Record {index}: invalid {field}')
        if row['split'] not in ('train', 'val', 'test'):
            raise ValueError(f'Record {index}: invalid split')

    by_intent = defaultdict(set)

    for row in records:
        by_intent[row["intent_id"]].add(row["split"])

    intent_overlap = [
        {
            "intent_id": intent_id,
            "splits": sorted(splits),
        }
        for intent_id, splits in sorted(by_intent.items())
        if len(splits) > 1
    ]

    exact_duplicates = []
    normalized_duplicates = []
    near_duplicates = []

    prepared = [
        (row, normalize_text(row["text"]))
        for row in records
    ]

    compared_pairs = 0

    for (a, text_a), (b, text_b) in combinations(prepared, 2):

        if a["split"] == b["split"]:
            continue

        if a["intent_id"] == b["intent_id"]:
            continue

        compared_pairs += 1

        finding = {
            "prompt_a": a["prompt_id"],
            "prompt_b": b["prompt_id"],
            "intent_a": a["intent_id"],
            "intent_b": b["intent_id"],
            "split_a": a["split"],
            "split_b": b["split"],
        }

        if a["text"] == b["text"]:
            exact_duplicates.append(finding)
            continue

        if text_a == text_b:
            normalized_duplicates.append(finding)
            continue

        if a["language"] != b["language"]:
            continue

        if min(len(text_a), len(text_b)) < 20:
            continue

        matcher = SequenceMatcher(
            None,
            text_a,
            text_b,
            autojunk=False,
        )

        if matcher.quick_ratio() < threshold:
            continue

        similarity = max(
            matcher.ratio(),
            SequenceMatcher(None, text_b, text_a, autojunk=False).ratio(),
        )

        if similarity >= threshold:
            near_duplicates.append({
                **finding,
                "similarity": round(similarity, 6),
            })

    return {
        "audit_version": 1,
        "prompt_count": len(records),
        "intent_count": len(by_intent),
        "similarity_threshold": threshold,
        "minimum_near_duplicate_length": 20,
        "cross_split_pairs": compared_pairs,
        "intent_overlap": intent_overlap,
        "exact_duplicates": exact_duplicates,
        "normalized_duplicates": normalized_duplicates,
        "near_duplicates": near_duplicates,
        "finding_counts": {
            "intent_overlap": len(intent_overlap),
            "exact_duplicates": len(exact_duplicates),
            "normalized_duplicates": len(normalized_duplicates),
            "near_duplicates": len(near_duplicates),
        },
    }


def main():
    parser = argparse.ArgumentParser(
        description="Audit cross-split dataset leakage"
    )

    parser.add_argument("--dataset", required=True)
    parser.add_argument("--threshold", type=float, default=0.90)

    args = parser.parse_args()

    path = Path(args.dataset)

    raw = path.read_bytes()
    records = [
        json.loads(line)
        for line in raw.decode('utf-8').splitlines()
    ]

    report = audit_records(records, args.threshold)
    report['dataset_file'] = path.name
    report['dataset_sha256'] = hashlib.sha256(raw).hexdigest()

    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
