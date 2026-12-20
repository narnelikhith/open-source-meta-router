"""Offline multilingual token consumption analysis."""

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path

from router_proto import (
    load_jsonl,
    validate_coverage,
    replay,
    is_success,
    is_truncated,
    valid_metric,
)


def analyze(prompts, results):
    models = sorted({r["model_name"] for r in results})

    validate_coverage(prompts, results, models)

    # Reuse replay validation for duplicate records,
    # required fields and mixed experimental runs.
    replay(prompts, results, lambda text: models[0])

    prompt_index = {
        p["prompt_id"]: p for p in prompts
    }

    rows = []

    for result in results:
        if result["repeat_index"] != 0:
            continue

        prompt = prompt_index[result["prompt_id"]]

        for field in ("input_tokens", "output_tokens"):
            if field not in result:
                raise ValueError(f"Missing required token field: {field}")
            value = result[field]

            if value is not None and (
                type(value) is not int or value < 0
            ):
                raise ValueError(
                    f"Invalid {field}: {result['prompt_id']}"
                )

        rows.append({
            "model": result["model_name"],
            "intent_id": prompt["intent_id"],
            "prompt_id": prompt["prompt_id"],
            "language": prompt["language"],
            "form": prompt["form"],
            "input_tokens": result.get("input_tokens"),
            "output_tokens": result.get("output_tokens"),
            "cost_usd": result.get("cost_usd"),
            "success": is_success(result),
            "truncated": is_truncated(result),
        })

    return rows


def summarize(rows, group_fields):
    groups = defaultdict(list)

    for row in rows:
        key = tuple(row[field] for field in group_fields)
        groups[key].append(row)

    summaries = []

    for key, group in sorted(groups.items()):
        inputs = [
            r["input_tokens"] for r in group
            if r["input_tokens"] is not None
        ]

        outputs = [
            r["output_tokens"] for r in group
            if r["output_tokens"] is not None
        ]

        costs = [
            r["cost_usd"] for r in group
            if valid_metric(r["cost_usd"])
        ]

        summary = dict(zip(group_fields, key))

        summary.update({
            "requests": len(group),
            "successful": sum(r["success"] for r in group),
            "truncated": sum(r["truncated"] for r in group),
            "input_token_records": len(inputs),
            "output_token_records": len(outputs),
            "total_input_tokens": sum(inputs) if inputs else None,
            "total_output_tokens": sum(outputs) if outputs else None,
            "mean_input_tokens": (
                round(statistics.mean(inputs), 2)
                if inputs else None
            ),
            "mean_output_tokens": (
                round(statistics.mean(outputs), 2)
                if outputs else None
            ),
            "median_input_tokens": (
                statistics.median(inputs)
                if inputs else None
            ),
            "known_cost_usd": (
                round(sum(costs), 6) if costs else None
            ),
            "known_cost_records": len(costs),
            "unknown_cost_records": len(group) - len(costs),
            "truncation_rate_pct": round(
                100 * sum(r["truncated"] for r in group)
                / len(group), 2
            ),
        })

        summaries.append(summary)

    return summaries


def english_ratios(rows, exclude_intents=()):
    english = {}

    for row in rows:
        if row["language"] == "en" and row["form"] == "english":
            key = (row["model"], row["intent_id"])

            if key in english:
                raise ValueError(
                    f"Duplicate English reference: {key}"
                )

            english[key] = row["input_tokens"]

    ratios = []

    for row in rows:
        if row["intent_id"] in exclude_intents:
            continue
        if row["language"] == "en":
            continue

        key = (row["model"], row["intent_id"])

        if key not in english:
            raise ValueError(
                f"Missing English reference: {key}"
            )

        baseline = english[key]
        tokens = row["input_tokens"]

        ratio = (
            round(tokens / baseline, 4)
            if baseline is not None
            and baseline > 0
            and tokens is not None
            else None
        )

        ratios.append({
            "model": row["model"],
            "intent_id": row["intent_id"],
            "prompt_id": row["prompt_id"],
            "language": row["language"],
            "form": row["form"],
            "input_tokens": tokens,
            "english_input_tokens": baseline,
            "english_relative_ratio": ratio,
        })

    return ratios


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No analysis rows for {path}")

    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved: {path} | Rows: {len(rows)}")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--prompts", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument("--out-dir", required=True)

    parser.add_argument("--exclude-intent", action="append", default=[])

    args = parser.parse_args()

    prompts = load_jsonl(args.prompts)
    results = load_jsonl(args.results)

    rows = analyze(prompts, results)
    ratios = english_ratios(rows, args.exclude_intent)

    reports = {
        "token_details.csv": rows,
        "model_summary.csv": summarize(
            rows, ["model"]
        ),
        "language_summary.csv": summarize(
            rows, ["model", "language"]
        ),
        "form_summary.csv": summarize(
            rows, ["model", "form"]
        ),
        "language_form_summary.csv": summarize(
            rows, ["model", "language", "form"]
        ),
        "english_relative_ratios.csv": ratios,
    }

    if any(not report for report in reports.values()):
        parser.error("One or more analysis reports would be empty.")

    out = Path(args.out_dir)

    if any((out / name).exists() for name in reports):
        parser.error(
            "Analysis reports already exist. "
            "Choose a new output directory."
        )

    out.mkdir(parents=True, exist_ok=True)

    print("Analyzed records:", len(rows))
    print("English-relative comparisons:", len(ratios))

    for name, report in reports.items():
        write_csv(out / name, report)

    print("Token analysis completed.")


if __name__ == "__main__":
    main()