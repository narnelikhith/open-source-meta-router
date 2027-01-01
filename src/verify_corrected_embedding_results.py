"""Read-only verification of a completed corrected embedding screening run."""
import argparse
from collections import Counter
import math
import json
from pathlib import Path
import sys

import numpy as np

from src import audit_corrected_embeddings as c
from src import triage_embeddings as t
from src.consolidate_dataset import ROOT, canonical_digest, digest, read_json, require

EVIDENCE = ROOT / "data/reviews/corrected_embedding_verification.json"


def equal_report(actual, expected, path="report"):
    """Reject changed keys, IDs, content or status; allow float roundoff only."""
    require(type(actual) is type(expected), f"Type mismatch at {path}")
    if isinstance(actual, dict):
        require(actual.keys() == expected.keys(), f"Key mismatch at {path}")
        for key in actual:
            equal_report(actual[key], expected[key], f"{path}.{key}")
    elif isinstance(actual, list):
        require(len(actual) == len(expected), f"Length mismatch at {path}")
        for i, (a, b) in enumerate(zip(actual, expected)):
            equal_report(a, b, f"{path}[{i}]")
    elif isinstance(actual, float):
        require(math.isfinite(actual) and math.isfinite(expected)
                and t.close(actual, expected), f"Score mismatch at {path}")
    else:
        require(actual == expected, f"Value mismatch at {path}")


def verify_reuse(old, new, old_lengths, new_lengths, expected):
    require(old.shape == new.shape and old.dtype == new.dtype
            and old_lengths.shape == new_lengths.shape
            and old_lengths.dtype == new_lengths.dtype, "Cache shape/dtype changed")
    same = np.all(old == new, axis=1) & (old_lengths == new_lengths)
    require(np.flatnonzero(~same).tolist() == expected,
            "Changed vector rows do not match revised text IDs")
    return int(same.sum())


def verify(parent_dir, corrected_dir, evidence):
    pc, pv, cfg, views, concepts, changes, manifest = c.plan()
    files = {name: corrected_dir / (name + ".json") for name in
             ("configuration", "report", "summary", "review_queue", "comparison")}
    require({k: digest(p.read_bytes()) for k, p in files.items()}
            == evidence["corrected_report_file_sha256"], "Corrected report file checksum mismatch")
    records = {k: read_json(p) for k, p in files.items()}
    r, s, q = records["report"], records["summary"], records["review_queue"]
    require(records["configuration"] == cfg, "Corrected configuration mismatch")
    pr, pm, pl, ps, pq = c.checked_parent(
        pc, pv, concepts, parent_dir / "report.json", parent_dir / "cache")
    require(r["encoder"]["parent_report_sha256"] == digest((parent_dir / "report.json").read_bytes())
            == s["parent_source_report_sha256"], "Parent report lineage mismatch")
    require(s["source_report_sha256"] == digest(files["report"].read_bytes()),
            "Corrected report lineage mismatch")
    require(q["summary"] == s, "Queue summary mismatch")
    driver = Path(c.__file__).read_bytes().replace(b"\r\n", b"\n")
    require(r["encoder"]["incremental_driver_sha256"] in
            {digest(driver), digest(driver.replace(b"\n", b"\r\n"))},
            "Incremental driver mismatch")
    for k, value in pr["encoder"].items():
        if k != "dataset_sha256":
            require(r["encoder"][k] == value, f"Encoder lineage mismatch: {k}")
    nm, nl = t.load_bound_cache(cfg, views, r, corrected_dir / "cache")
    provenance = {}
    for k in views:
        reused = verify_reuse(pm[k], nm[k], pl[k], nl[k], changes[k])
        provenance[k] = {"reused_count": reused, "encoded_count": len(changes[k]),
                         "encoded_ids": [views[k][i]["id"] for i in changes[k]],
                         "parent_matrix_sha256": pr["cache"][k]["matrix_sha256"]}
    require(provenance == r["incremental_provenance"] == s["incremental_provenance"],
            "Incremental provenance mismatch")
    base = c.a.analyse(cfg, views, concepts, nm, nl)
    equal_report(base, {k: r[k] for k in base})
    ns, nq = t.analyze(cfg, views, concepts, r, nm, nl)
    equal_report(nq, q["pairs"], "queue")
    equal_report({k: v for k, v in ns.items() if k != "limitations"},
                 {k: s[k] for k in ns if k != "limitations"}, "summary")
    equal_report(c.compare_queues(ps, pq, ns, nq, manifest), records["comparison"], "comparison")
    matrix = {k: c.a.matrix_digest(nm[k], nl[k]) for k in views}
    require(matrix == evidence["matrix_sha256"] == s["matrix_sha256"],
            "Verified matrix hashes differ from published evidence")
    priorities = [p for p in nq if p["priority"] in ("P1", "P2")]
    now = {tuple(p["intents"]): p for p in priorities}
    old = {tuple(p["intents"]): p for p in pq if p["priority"] in ("P1", "P2")}
    require(now.keys() == old.keys() and all(now[k]["priority"] == old[k]["priority"]
            for k in now), "Priority membership mismatch")
    require(dict(Counter(p["priority"] for p in nq)) == evidence["priority_counts"],
            "Published priority counts mismatch")
    actual_payload = {tuple(p["intents"]) for p in priorities if p["translation_payload"]}
    actual_revised = {tuple(p["intents"]) for p in records["comparison"]["parent_priority_context_pairs"]}
    require({tuple(x["intents"]) for x in evidence["targeted_payload_assessments"]}
            == actual_payload and {tuple(x["intents"]) for x in evidence["revised_control_assessments"]}
            == actual_revised, "Targeted assessment coverage mismatch")
    rows = [json.loads(line) for line in c.DATASET.read_text(encoding="utf-8").splitlines()]
    controls = {x["intent_id"]: x for x in rows if x["language"] == "en"}
    for note in evidence["targeted_payload_assessments"] + evidence["revised_control_assessments"]:
        require(note["control_sha256"] == [canonical_digest(controls[i]) for i in note["intents"]],
                "Stale targeted assessment")
        require(note["leakage_verdict"] == "unadjudicated", "Unexpected leakage clearance")
    require(digest(c.DATASET.read_bytes()) == cfg["dataset_sha256"]
            and digest(c.a.DATASET.read_bytes()) == pc["dataset_sha256"], "Dataset changed")
    return {"vectors_verified": sum(len(x) for x in nm.values()),
            "exact_reuse": sum(x["reused_count"] for x in provenance.values()),
            "changed_vectors": sum(x["encoded_count"] for x in provenance.values()),
            "intent_pairs": len(nq), "priority_pairs": len(now),
            "payload_candidates": len(actual_payload), "revised_priority_pairs": len(actual_revised)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-dir", type=Path, default=c.a.OUTPUT)
    parser.add_argument("--corrected-dir", type=Path, default=c.OUTPUT)
    args = parser.parse_args()
    try:
        result = verify(args.parent_dir, args.corrected_dir, read_json(EVIDENCE))
        print("OK: " + ", ".join(f"{k}={v}" for k, v in result.items()))
        print("Reports and scores reproduced from supplied vectors; no inference or writes.")
        print("All leakage verdicts remain unadjudicated; dataset not frozen.")
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Corrected result verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
