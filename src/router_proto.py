"""Prototype rule-based router and offline replay.

Placeholder policy: not validated, no quality measured.
"""
import argparse
import json
import math
import statistics
import sys

SCRIPT_RANGES = {
    "te": (0x0C00, 0x0C7F),
    "ta": (0x0B80, 0x0BFF),
    "hi": (0x0900, 0x097F),
}
TRUNCATION = {"length", "max_tokens", "max_output_tokens"}


def detect_script(text):
    counts = {name: 0 for name in SCRIPT_RANGES}
    counts["latin"] = 0
    for ch in text:
        code = ord(ch)
        for name, (lo, hi) in SCRIPT_RANGES.items():
            if lo <= code <= hi and ch.isalpha():
                counts[name] += 1
                break
        else:
            if ch.isascii() and ch.isalpha():
                counts["latin"] += 1
    if sum(counts.values()) == 0:
        return "unknown"
    highest = max(counts.values())
    winners = [name for name, count in counts.items() if count == highest]
    return winners[0] if len(winners) == 1 else "unknown"


def make_chooser(by_script, default):
    def choose(text):
        return by_script.get(detect_script(text), default)
    return choose


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON in {path}, line {line_no}: {exc.msg}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"Expected JSON object in {path}, line {line_no}")
            rows.append(row)
    return rows


def is_success(r):
    raw = r.get("raw_output")
    return r.get("error_code") is None and isinstance(raw, str) and bool(raw.strip())


def is_truncated(r):
    reason = str(r.get("finish_reason") or "").split(".")[-1].lower()
    return is_success(r) and reason in TRUNCATION


def valid_metric(value):
    return type(value) in (int, float) and value >= 0 and (type(value) is int or math.isfinite(value))


def summarize(rows):
    n = len(rows)
    latency = [r["latency_ms"] for r in rows if is_success(r) and valid_metric(r.get("latency_ms"))]
    costs = [r["cost_usd"] for r in rows if valid_metric(r.get("cost_usd"))]
    return {
        "requests": n,
        "success_rate": round(sum(map(is_success, rows)) / n, 3) if n else None,
        "truncated": sum(map(is_truncated, rows)),
        "mean_final_attempt_latency_ms": round(sum(latency) / len(latency)) if latency else None,
        "median_final_attempt_latency_ms": statistics.median(latency) if latency else None,
        "known_cost_usd": round(sum(costs), 6) if costs else None,
        "unknown_cost_records": n - len(costs),
    }


def validate_prompt(row):
    if not isinstance(row, dict):
        raise ValueError("Invalid prompt record")
    for field in ("prompt_id", "text"):
        if not isinstance(row.get(field), str) or not row[field].strip():
            raise ValueError(f"Invalid prompt field: {field}")


def validate_result(row):
    if not isinstance(row, dict):
        raise ValueError("Invalid result record")
    for field in ("prompt_id", "model_name"):
        if not isinstance(row.get(field), str) or not row[field].strip():
            raise ValueError(f"Invalid result field: {field}")
    repeat = row.get("repeat_index")
    if type(repeat) is not int or repeat < 0:
        raise ValueError("Invalid result field: repeat_index")
    for field in ("raw_output", "error_code", "finish_reason"):
        if field not in row or (row[field] is not None and not isinstance(row[field], str)):
            raise ValueError(f"Invalid result field: {field}")
    for field in ("latency_ms", "cost_usd"):
        if field not in row or (row[field] is not None and not valid_metric(row[field])):
            raise ValueError(f"Invalid result field: {field}")


def replay(prompts, results, chooser):
    for p in prompts:
        validate_prompt(p)
    for r in results:
        validate_result(r)
    run_ids = set()
    for r in results:
        run_id = r.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("Invalid or missing run ID")
        run_ids.add(run_id)
    if len(run_ids) > 1:
        raise ValueError("Mixed experimental run IDs")
    prompt_ids = set()
    for p in prompts:
        pid = p["prompt_id"]
        if pid in prompt_ids:
            raise ValueError(f"Duplicate prompt ID: {pid}")
        prompt_ids.add(pid)
    index = {}
    seen = set()
    for r in results:
        key = (r["prompt_id"], r["model_name"], r.get("repeat_index", 0))
        if key in seen:
            raise ValueError(f"Duplicate result key: {key}")
        seen.add(key)
        if key[2] == 0:
            index[key[:2]] = r
    rows, missing = [], 0
    for p in prompts:
        record = index.get((p["prompt_id"], chooser(p["text"])))
        if record is None:
            missing += 1
        else:
            rows.append(record)
    return summarize(rows), missing


def validate_coverage(prompts, results, models):
    if not prompts or not models:
        raise ValueError("Empty prompts or models")
    expected = {(p["prompt_id"], m) for p in prompts for m in models}
    actual = {(r["prompt_id"], r["model_name"]) for r in results if r["repeat_index"] == 0}
    missing = expected - actual
    unexpected = actual - expected
    if missing or unexpected:
        raise ValueError(f"Incomplete replay coverage: missing={len(missing)}, unexpected={len(unexpected)}")
    return len(expected)


def validate_policy(items, default, models):
    if default not in models:
        raise ValueError(f"Unknown default model: {default}")
    allowed = set(SCRIPT_RANGES) | {"latin", "unknown"}
    mapping = {}
    for item in items:
        if item.count("=") != 1:
            raise ValueError(f"Invalid mapping: {item}")
        script, model = item.split("=", 1)
        if script not in allowed:
            raise ValueError(f"Unknown script: {script}")
        if script in mapping:
            raise ValueError(f"Duplicate script mapping: {script}")
        if model not in models:
            raise ValueError(f"Unknown mapped model: {model}")
        mapping[script] = model
    return mapping


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--default", required=True, help="fallback model name")
    ap.add_argument("--map", action="append", default=[], help="script=model, e.g. te=qwen3_8b")
    a = ap.parse_args()

    prompts, results = load_jsonl(a.prompts), load_jsonl(a.results)
    models = sorted({r["model_name"] for r in results})
    try:
        by_script = validate_policy(a.map, a.default, models)
        validate_coverage(prompts, results, models)
    except ValueError as exc:
        ap.error(str(exc))

    policies = {"rule_router": make_chooser(by_script, a.default)}
    for m in models:
        policies[f"always_{m}"] = (lambda t, m=m: m)

    for name, chooser in policies.items():
        summary, missing = replay(prompts, results, chooser)
        print(name, summary, f"missing={missing}")


if __name__ == "__main__":
    main()
