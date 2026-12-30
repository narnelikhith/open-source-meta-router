"""Audit the translation payloads, without the localized instructions.

A repeated source or target reference can be hidden by instruction wording
or different translation directions. Count each unique intent's source
and reference once, then apply the existing cross-split lexical audit
to those payloads. Use only schema-version-2 translation records.
"""

from pathlib import Path
import argparse
import hashlib
import json

from src.audit_dataset import audit_records


def audit_translation_content(records, threshold=0.90):
    """Compare source/source, reference/reference and source/reference.

    Payload IDs are `intent_id.source_text` or `intent_id.reference`,
    not real prompt IDs. A source/reference pair from the same intent
    is never a leakage finding. Repeated instruction variants do not
    multiply the number of comparisons.

    This is a lexical check, not a semantic-equivalence test. Reject
    inconsistent intent payloads rather than choosing an arbitrary row.
    """
    groups = {}
    fields = ("source_text", "source_language", "reference", "target_language", "split")
    for row in records:
        if row.get("task") != "translate" or row.get("schema_version") != 2:
            continue
        iid = row.get("intent_id")
        if not isinstance(iid, str) or not iid.strip():
            raise ValueError("Missing translation intent ID")
        values = tuple(row.get(field) for field in fields)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError(f"{iid}: incomplete translation payload")
        if values[1] not in ("en", "te", "ta", "hi") or values[3] not in ("en", "te", "ta", "hi"):
            raise ValueError(f"{iid}: invalid translation language")
        if iid in groups and groups[iid] != values:
            raise ValueError(f"{iid}: inconsistent translation payload or split")
        groups[iid] = values

    if not groups:
        raise ValueError("No structured translation intents to audit")

    payloads = []
    for iid, (source, source_language, reference, target_language, split) in sorted(groups.items()):
        for field, text, language in (("source_text", source, source_language),
                                      ("reference", reference, target_language)):
            payloads.append({
                "intent_id": iid,
                "prompt_id": f"{iid}.{field}",
                "text": text,
                "language": language,
                "form": "translation_payload",
                "split": split,
            })

    report = audit_records(payloads, threshold=threshold)
    report["payload_count"] = report.pop("prompt_count")
    report["translation_intent_count"] = report.pop("intent_count")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--threshold", type=float, default=0.90)
    args = parser.parse_args()
    path = Path(args.dataset)
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    report = audit_translation_content(rows, threshold=args.threshold)
    report["dataset_file"] = path.name
    report["dataset_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
