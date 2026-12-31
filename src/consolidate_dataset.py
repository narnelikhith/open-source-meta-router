"""Rebuild the full candidate without modifying any source component.

Run from the repository root: python -m src.consolidate_dataset --check --audit
Without --check, publish a new dataset and deterministic manifest, refusing
to overwrite differing files. --output-dir permits an independent rebuild.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from src.audit_dataset import audit_records
from src.audit_translation import audit_translation_content
from src.expand_dataset import expand_intents, validate_allocation, write_validated_dataset, publish_file
from src.validate_data import EXPECTED_MATRIX

ROOT = Path(__file__).resolve().parents[1]
NAME = "multilingual_full_candidate"
INVENTORY = "configs/dataset_components.json"
CONFIG = "configs/dataset_expansion_full.json"
ALLOCATION = "data/prompts/intent_allocation_full.json"
AUDIT = "data/reviews/full_dataset_audit.json"
FIELDS = ("language", "form", "task", "difficulty", "split", "provenance",
          "review_status", "reference_type")
EXPECTED = {
    "language": {"en": 150, "hi": 450, "ta": 450, "te": 450},
    "form": {"english": 150, "native": 450, "romanized": 450, "codemixed": 450},
    "task": {"chat": 200, "factual": 200, "summarize": 200, "translate": 200,
             "reasoning": 200, "math": 250, "coding": 250},
    "difficulty": {"easy": 510, "medium": 530, "hard": 460},
    "split": {"train": 840, "val": 180, "test": 480},
    "provenance": {"machine": 1500},
    "review_status": {"unreviewed": 1500},
    "reference_type": {"short_answer": 830, "exact": 270, "none": 200,
                       "translation": 200},
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=unique_object)


def canonical_digest(value):
    """Hash JSON content independently of indentation and CRLF/LF."""
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False).encode("utf-8"))


def read_json(path):
    return parse(path.read_text(encoding="utf-8"))


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, indent=2) + "\n").encode("utf-8")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_json(path, expected):
    value = read_json(path)
    require(canonical_digest(value) == expected, f"JSON checksum mismatch: {path.name}")
    return value


def counts(rows):
    return {field: dict(sorted(Counter(r[field] for r in rows).items()))
            for field in FIELDS}


def verify_groups(rows, allocation):
    """Enforce exact coverage, metadata and mechanically comparable references."""
    seen = set()
    groups = defaultdict(list)
    for row in rows:
        pid, iid = row["prompt_id"], row["intent_id"]
        require(pid not in seen, f"Duplicate prompt ID: {pid}")
        seen.add(pid)
        require(iid in allocation, f"Unallocated intent: {iid}")
        require(pid == f'{iid}_{row["language"]}_{row["form"]}', f"Invalid prompt ID: {pid}")
        for field in ("task", "split"):
            require(row[field] == allocation[iid][field], f"{pid}: allocation {field} mismatch")
        require(row["source_prompt_id"] == (None if row["language"] == "en" else iid + "_en_english"),
                f"{pid}: incorrect English source link")
        groups[iid].append(row)
    require(set(groups) == set(allocation), "Missing or unexpected intent IDs")
    for iid, group in sorted(groups.items()):
        require(len(group) == 10 and {(r["language"], r["form"]) for r in group} == EXPECTED_MATRIX,
                f"{iid}: incomplete or duplicate variant matrix")
        first = group[0]
        for field in ("task", "split", "difficulty", "reference_type", "schema_version",
                      "provenance", "review_status", "source_license", "transliteration_tool"):
            require(all(r[field] == first[field] for r in group), f"{iid}: inconsistent {field}")
        # These tasks use a single language-independent solution or one fixed
        # target-language translation. Localized short answers are not compared
        # by raw string equality.
        if first["task"] in ("math", "coding", "translate", "chat"):
            require(all(r["reference"] == first["reference"] for r in group),
                    f"{iid}: conflicting references")
        if first["task"] == "translate":
            for field in ("source_text", "source_language", "target_language"):
                require(all(r[field] == first[field] for r in group),
                        f"{iid}: conflicting translation {field}")
    return groups


def assemble(root=ROOT):
    """Verify the inventory and return unchanged component bytes and manifest."""
    inventory = read_json(root / INVENTORY)
    require(inventory["inventory_version"] == 1, "Unsupported inventory version")
    require(inventory["owner_confirmed_source_commit"] == "2a0f655", "Unexpected source checkpoint")
    config = verify_json(root / CONFIG, inventory["config_json_sha256"])
    allocation = verify_json(root / ALLOCATION, inventory["allocation_json_sha256"])
    allocation_map = validate_allocation(allocation, config)
    require(len(inventory["components"]) == 8, "Expected eight components")
    sources, chunks, rows, entries = [], [], [], []
    used_paths = set()
    next_intent = 6
    for part in inventory["components"]:
        path = root / part["dataset"]
        source_path = root / part["intent_source"]
        manifest_path = path.with_suffix(".manifest.json")
        for item in (path, source_path, manifest_path):
            require(item.resolve().is_relative_to(root.resolve()), f"Invalid component path: {item}")
            require(item.resolve() not in used_paths, f"Repeated component path: {item}")
            used_paths.add(item.resolve())
        raw = path.read_bytes()
        require(digest(raw) == part["sha256"], f"Component checksum mismatch: {path.name}")
        require(raw.endswith(b"\n") and b"\r" not in raw, f"Expected LF JSONL: {path.name}")
        manifest = verify_json(manifest_path, part["manifest_json_sha256"])
        source = verify_json(source_path, part["intent_source_json_sha256"])
        batch = [parse(line) for line in raw.decode("utf-8").split("\n")[:-1]]
        n = part["prompt_count"]
        first, last = part["first_intent"], part["last_intent"]
        require(first == f"INT{next_intent:03d}", f"Noncontiguous component: {path.name}")
        end = int(last[3:])
        require(end >= next_intent and last == f"INT{end:03d}", f"Invalid range: {path.name}")
        expected_ids = {f"INT{i:03d}" for i in range(next_intent, end + 1)}
        require(n == 10 * len(expected_ids) == len(batch), f"Wrong component size: {path.name}")
        require({r["intent_id"] for r in batch} == expected_ids, f"Wrong intent range: {path.name}")
        require(len(source) == len(expected_ids) and {r["intent_id"] for r in source} == expected_ids,
                f"Wrong intent source range: {source_path.name}")
        require(manifest["dataset_file"] == path.name and manifest["dataset_sha256"] == part["sha256"]
                and manifest["prompt_count"] == n and manifest["intent_count"] == len(expected_ids),
                f"Component manifest mismatch: {path.name}")
        for field, actual in counts(batch).items():
            if field + "_counts" in manifest:
                require(manifest[field + "_counts"] == actual, f"Manifest {field} mismatch: {path.name}")
        chunks.append(raw)
        rows.extend(batch)
        sources.extend(source)
        entries.append(dict(part))
        next_intent = end + 1
    require(next_intent == 156 and len(rows) == config["target_prompts"] == 1500,
            "Incorrect complete candidate size")
    groups = verify_groups(rows, allocation_map)
    require(len(groups) == 150, "Incorrect intent count")
    actual = counts(rows)
    require(actual == EXPECTED, "Unexpected consolidated distributions")
    # Re-expand with the approved allocation. The writer also performs the
    # existing full-matrix schema, script and duplicate-text validation.
    regenerated = expand_intents(sources, allocation, config=config, require_complete=True)
    raw = b"".join(chunks)
    require(digest(raw) == inventory["expected_dataset_sha256"], "Full dataset checksum mismatch")
    with tempfile.TemporaryDirectory(prefix="dataset_rebuild_") as tmp:
        rebuilt = Path(tmp) / (NAME + ".jsonl")
        require(write_validated_dataset(regenerated, rebuilt) == 1500, "Rebuild count mismatch")
        require(rebuilt.read_bytes() == raw, "Rebuild differs from original component bytes")
    manifest = {
        "manifest_version": 1,
        "dataset_version": NAME,
        "dataset_file": NAME + ".jsonl",
        "status": "candidate_unfrozen",
        "owner_confirmed_source_commit": inventory["owner_confirmed_source_commit"],
        "schema_versions": sorted(set(r["schema_version"] for r in rows)),
        "dataset_sha256": digest(raw),
        "prompt_count": len(rows),
        "intent_count": len(groups),
        "target_prompts": config["target_prompts"],
        "target_intents": config["target_intents"],
        "split_seed": config["seed"],
        "inventory_json_sha256": canonical_digest(inventory),
        "allocation_json_sha256": inventory["allocation_json_sha256"],
        "config_json_sha256": inventory["config_json_sha256"],
        "components": entries,
        "independent_human_verification": False,
        "independent_human_review_count": 0,
        "final_quality_audit_complete": False,
        **{field + "_counts": value for field, value in actual.items()},
        "task_by_split_counts": {
            task: dict(sorted(Counter(r["split"] for r in rows if r["task"] == task).items()))
            for task in sorted(actual["task"])
        },
        "task_by_difficulty_counts": {
            task: dict(sorted(Counter(r["difficulty"] for r in rows if r["task"] == task).items()))
            for task in sorted(actual["task"])
        },
    }
    return raw, manifest, rows


def build_audit(rows, manifest):
    report = audit_records(rows)
    report.update(dataset_file=manifest["dataset_file"],
                  dataset_sha256=manifest["dataset_sha256"],
                  component_sha256={Path(p["dataset"]).name: p["sha256"] for p in manifest["components"]},
                  translation_content_audit=audit_translation_content(rows))
    return report


def check_audit(report):
    for name, counts_ in (("prompt", report["finding_counts"]),
                          ("translation payload", report["translation_content_audit"]["finding_counts"])):
        require(not any(counts_.values()), f"{name} leakage findings: {counts_}")


def materialize(outputs, check=False):
    """Verify existing outputs before writing any; never overwrite them."""
    missing = {}
    for path, content in outputs.items():
        if path.exists():
            require(path.read_bytes() == content, f"Existing output differs: {path}")
        elif check:
            raise FileNotFoundError(f"Missing output: {path}")
        else:
            missing[path] = content
    created = []
    try:
        for path, content in missing.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(content)
            try:
                publish_file(tmp, path)
                created.append(path)
            finally:
                tmp.unlink(missing_ok=True)
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data/prompts")
    parser.add_argument("--check", action="store_true", help="Verify outputs without writing")
    parser.add_argument("--audit", action="store_true", help="Recompute both leakage audits")
    args = parser.parse_args(argv)
    try:
        raw, manifest, rows = assemble()
        outputs = {args.output_dir / (NAME + ".jsonl"): raw,
                   args.output_dir / (NAME + ".manifest.json"): json_bytes(manifest)}
        if args.audit:
            report = build_audit(rows, manifest)
            check_audit(report)
            # The versioned audit lives in data/reviews. Independent rebuilds
            # keep all artifacts under the specified output directory.
            path = (ROOT / AUDIT if args.output_dir.resolve() == (ROOT / "data/prompts").resolve()
                    else args.output_dir / "full_dataset_audit.json")
            # JSON report is not byte-pinned: Windows may check it out as CRLF.
            if path.exists():
                require(read_json(path) == report, f"Existing audit differs: {path}")
            else:
                outputs[path] = json_bytes(report)
        materialize(outputs, check=args.check)
        print(f"OK: {manifest['prompt_count']} prompts, {manifest['intent_count']} intents; all eight component checksums verified.")
        print(f"Dataset SHA-256: {manifest['dataset_sha256']}")
        print("Byte-identical reconstruction; full matrix valid; candidate is not frozen.")
        if args.audit:
            print(f"Leakage: {report['cross_split_pairs']} prompt pairs and "
                  f"{report['translation_content_audit']['cross_split_pairs']} translation payload pairs; zero findings.")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
