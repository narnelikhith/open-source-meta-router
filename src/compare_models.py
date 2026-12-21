from pathlib import Path

if __package__:
    from .router_proto import (
        load_jsonl,
        is_success,
        is_truncated,
        valid_metric,
        validate_prompt,
        validate_result,
        detect_script,
    )
else:
    from router_proto import (
        load_jsonl,
        is_success,
        is_truncated,
        valid_metric,
        validate_prompt,
        validate_result,
        detect_script,
    )


ROOT = Path(__file__).resolve().parents[1]

EXPECTED_MODELS = (
    "gemini_flash_lite",
    "qwen3_8b",
    "gemma3_4b",
)

IDENTITY_FIELDS = (
    "run_id",
    "prompt_id",
    "model_name",
    "repeat_index",
)

JUDGE_FIELDS = (
    "scorer",
    "scorer_version",
    "scoring_prompt_version",
    "rubric_version",
)

POINT_LIMITS = {
    "correctness": 30,
    "relevance_instruction": 25,
    "language": 15,
    "script": 5,
    "completeness": 15,
    "clarity": 10,
}


def require_text(row, field):
    value = row.get(field)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid text field: {field}")

    return value


def response_key(row):
    for field in IDENTITY_FIELDS[:3]:
        require_text(row, field)

    repeat = row.get("repeat_index")

    if type(repeat) is not int or repeat < 0:
        raise ValueError("Invalid repeat_index")

    return tuple(row[field] for field in IDENTITY_FIELDS)


def judge_key(row):
    return tuple(
        require_text(row, field)
        for field in JUDGE_FIELDS
    )


def validate_score(row):
    response_key(row)
    judge_key(row)

    for field in ("score", "language_fidelity"):
        value = row.get(field)

        if not valid_metric(value) or value > 1:
            raise ValueError(f"Invalid score field: {field}")

    components = row.get("component_scores")

    if not isinstance(components, dict):
        raise ValueError("Invalid component_scores")

    if set(components) != set(POINT_LIMITS):
        raise ValueError("Unexpected score components")

    for field, maximum in POINT_LIMITS.items():
        value = components[field]

        if type(value) is not int or not 0 <= value <= maximum:
            raise ValueError(f"Invalid component: {field}")

    expected_score = sum(components.values()) / 100

    expected_fidelity = (
        components["language"] + components["script"]
    ) / 20

    if abs(row["score"] - expected_score) > 0.000001:
        raise ValueError("Quality score mismatch")

    if abs(row["language_fidelity"] - expected_fidelity) > 0.000001:
        raise ValueError("Language fidelity mismatch")

    require_text(row, "rationale")


def validate_tokens(row):
    for field in ("input_tokens", "output_tokens"):
        if field not in row:
            raise ValueError(f"Missing token field: {field}")

        value = row[field]

        if value is not None:
            if type(value) is not int or value < 0:
                raise ValueError(f"Invalid token field: {field}")


def match_records(
    prompts,
    results,
    scores,
    expected_models=EXPECTED_MODELS,
    allow_missing_scores=False,
):
    if not prompts or not results:
        raise ValueError("Empty benchmark inputs")

    models = set(expected_models)

    if not models or len(models) != len(expected_models):
        raise ValueError("Invalid expected model list")

    prompt_index = {}

    for prompt in prompts:
        validate_prompt(prompt)

        for field in (
            "intent_id",
            "language",
            "form",
            "task",
            "difficulty",
        ):
            require_text(prompt, field)

        prompt_id = prompt["prompt_id"]

        if prompt_id in prompt_index:
            raise ValueError(f"Duplicate prompt: {prompt_id}")

        prompt_index[prompt_id] = prompt

    result_index = {}
    coverage = set()

    for result in results:
        validate_result(result)
        validate_tokens(result)

        key = response_key(result)

        if key in result_index:
            raise ValueError(f"Duplicate response: {key}")

        if result["prompt_id"] not in prompt_index:
            raise ValueError(f"Unknown prompt: {key}")

        if result["model_name"] not in models:
            raise ValueError(f"Unexpected model: {key}")

        if result["repeat_index"] != 0:
            raise ValueError("Pilot requires repeat_index 0")

        pair = (
            result["prompt_id"],
            result["model_name"],
        )

        if pair in coverage:
            raise ValueError(
                f"Duplicate prompt-model pair across runs: {pair}"
            )

        coverage.add(pair)
        result_index[key] = result

    expected = {
        (prompt_id, model)
        for prompt_id in prompt_index
        for model in models
    }

    missing = expected - coverage
    unexpected = coverage - expected

    if missing or unexpected:
        raise ValueError(
            f"Coverage mismatch: "
            f"missing={len(missing)}, "
            f"unexpected={len(unexpected)}"
        )

    score_index = {}
    judge_versions = set()

    for score in scores:
        validate_score(score)

        key = response_key(score)
        judge_versions.add(judge_key(score))

        if key in score_index:
            raise ValueError(f"Duplicate score: {key}")

        if key not in result_index:
            raise ValueError(f"Unmatched score: {key}")

        if not is_success(result_index[key]):
            raise ValueError(
                f"Score attached to failed response: {key}"
            )

        score_index[key] = score

    if len(judge_versions) > 1:
        raise ValueError("Mixed judge or rubric versions")

    successful_keys = {
        key
        for key, result in result_index.items()
        if is_success(result)
    }

    missing_scores = successful_keys - set(score_index)

    if missing_scores and not allow_missing_scores:
        raise ValueError(
            f"Missing scores: {len(missing_scores)}"
        )

    rows = []

    for key in sorted(result_index):
        result = result_index[key]
        prompt = prompt_index[result["prompt_id"]]
        score = score_index.get(key)

        rows.append({
            "run_id": result["run_id"],
            "prompt_id": result["prompt_id"],
            "intent_id": prompt["intent_id"],
            "model_name": result["model_name"],
            "repeat_index": result["repeat_index"],
            "language": prompt["language"],
            "form": prompt["form"],
            "script": detect_script(prompt["text"]),
            "task": prompt["task"],
            "difficulty": prompt["difficulty"],
            "success": is_success(result),
            "truncated": is_truncated(result),
            "finish_reason": result["finish_reason"],
            "error_code": result["error_code"],
            "latency_ms": result["latency_ms"],
            "input_tokens": result["input_tokens"],
            "output_tokens": result["output_tokens"],
            "cost_usd": result["cost_usd"],
            "scored": score is not None,
            "score": score["score"] if score else None,
            "language_fidelity": (
                score["language_fidelity"] if score else None
            ),
            "scorer": score["scorer"] if score else None,
            "scorer_version": (
                score["scorer_version"] if score else None
            ),
            "scoring_prompt_version": (
                score["scoring_prompt_version"] if score else None
            ),
            "rubric_version": (
                score["rubric_version"] if score else None
            ),
            "rationale": score["rationale"] if score else None,
        })

    return rows
def percentage(numerator, denominator):
    if denominator == 0:
        return None

    return round(100 * numerator / denominator, 2)


def mean_value(values):
    values = [v for v in values if v is not None]

    if not values:
        return None

    return round(sum(values) / len(values), 2)


def summarize(rows, group_fields):
    from collections import defaultdict
    from statistics import median

    if not rows:
        raise ValueError("No records to summarize")

    if not group_fields:
        raise ValueError("No grouping fields supplied")

    groups = defaultdict(list)

    for row in rows:
        key = tuple(row[field] for field in group_fields)
        groups[key].append(row)

    summaries = []

    for key, group in sorted(groups.items()):
        total = len(group)

        successful = [
            r for r in group if r["success"]
        ]

        evaluated = [
            r for r in successful if r["scored"]
        ]

        truncated = [
            r for r in successful if r["truncated"]
        ]

        missing_scores = len(successful) - len(evaluated)

        quality_scores = [
            r["score"] for r in evaluated
        ]

        fidelity_scores = [
            r["language_fidelity"] for r in evaluated
        ]

        latencies = [
            r["latency_ms"]
            for r in successful
            if r["latency_ms"] is not None
        ]

        input_tokens = [
            r["input_tokens"]
            for r in group
            if r["input_tokens"] is not None
        ]

        output_tokens = [
            r["output_tokens"]
            for r in group
            if r["output_tokens"] is not None
        ]

        known_costs = [
            r["cost_usd"]
            for r in group
            if r["cost_usd"] is not None
        ]

        conditional_quality = (
            percentage(sum(quality_scores), len(evaluated))
        )

        end_to_end_quality = (
            percentage(sum(quality_scores), total)
            if missing_scores == 0
            else None
        )

        summary = dict(zip(group_fields, key))

        summary.update({
            "requests": total,
            "successful": len(successful),
            "failed": total - len(successful),
            "success_rate_pct": percentage(
                len(successful), total
            ),
            "evaluated": len(evaluated),
            "missing_evaluations": missing_scores,
            "evaluation_coverage_pct": percentage(
                len(evaluated), len(successful)
            ),
            "conditional_quality_pct": conditional_quality,
            "end_to_end_quality_pct": end_to_end_quality,
            "language_fidelity_pct": percentage(
                sum(fidelity_scores), len(evaluated)
            ),
            "perfect_scores": sum(
                score == 1 for score in quality_scores
            ),
            "zero_scores": sum(
                score == 0 for score in quality_scores
            ),
            "truncated": len(truncated),
            "truncation_rate_pct": percentage(
                len(truncated), len(successful)
            ),
            "latency_known_count": len(latencies),
            "mean_latency_ms": mean_value(latencies),
            "median_latency_ms": (
                round(median(latencies), 2)
                if latencies else None
            ),
            "input_tokens_known_count": len(input_tokens),
            "output_tokens_known_count": len(output_tokens),
            "total_input_tokens": (
                sum(input_tokens) if input_tokens else None
            ),
            "total_output_tokens": (
                sum(output_tokens) if output_tokens else None
            ),
            "mean_input_tokens": mean_value(input_tokens),
            "mean_output_tokens": mean_value(output_tokens),
            "known_cost_count": len(known_costs),
            "unknown_cost_count": total - len(known_costs),
            "known_cost_subtotal_usd": (
                round(sum(known_costs), 8)
                if known_costs else None
            ),
        })

        summaries.append(summary)

    return summaries
def dominates(a, b):
    metrics = (
        "quality_pct",
        "mean_latency_ms",
        "mean_total_tokens",
    )

    for row in (a, b):
        for field in metrics:
            if not valid_metric(row.get(field)):
                raise ValueError(
                    f"Invalid trade-off metric: {field}"
                )

    no_worse = (
        a["quality_pct"] >= b["quality_pct"]
        and a["mean_latency_ms"] <= b["mean_latency_ms"]
        and a["mean_total_tokens"] <= b["mean_total_tokens"]
    )

    strictly_better = (
        a["quality_pct"] > b["quality_pct"]
        or a["mean_latency_ms"] < b["mean_latency_ms"]
        or a["mean_total_tokens"] < b["mean_total_tokens"]
    )

    return no_worse and strictly_better


def tradeoff_analysis(rows, group_fields=()):
    group_fields = tuple(group_fields)

    if "model_name" in group_fields:
        raise ValueError(
            "model_name is added automatically"
        )

    summaries = summarize(
        rows,
        group_fields + ("model_name",),
    )

    groups = {}
    results = []

    for summary in summaries:
        count = summary["requests"]

        if summary["end_to_end_quality_pct"] is None:
            raise ValueError(
                "Incomplete quality evaluation"
            )

        if summary["successful"] != count:
            raise ValueError(
                "Trade-off analysis requires successful responses"
            )

        if summary["latency_known_count"] != count:
            raise ValueError(
                "Incomplete latency metrics"
            )

        if (
            summary["input_tokens_known_count"] != count
            or summary["output_tokens_known_count"] != count
        ):
            raise ValueError(
                "Incomplete token metrics"
            )

        total_tokens = (
            summary["total_input_tokens"]
            + summary["total_output_tokens"]
        )

        item = {
            field: summary[field]
            for field in group_fields
        }

        item.update({
            "model_name": summary["model_name"],
            "requests": count,
            "quality_pct": summary[
                "end_to_end_quality_pct"
            ],
            "mean_latency_ms": summary[
                "mean_latency_ms"
            ],
            "mean_total_tokens": round(
                total_tokens / count, 2
            ),
        })

        key = tuple(
            item[field] for field in group_fields
        )

        groups.setdefault(key, []).append(item)

    for key, group in sorted(groups.items()):
        for candidate in group:
            better_models = [
                other["model_name"]
                for other in group
                if other is not candidate
                and dominates(other, candidate)
            ]

            candidate["pareto_optimal"] = (
                not better_models
            )

            candidate["dominated_by"] = ",".join(
                sorted(better_models)
            )

            results.append(candidate)

    return results
def oracle_select(rows, allowed_models):
    from collections import defaultdict

    models = set(allowed_models)

    if not rows or not models:
        raise ValueError("Empty oracle inputs")

    expected_prompts = {
        row["prompt_id"] for row in rows
    }

    groups = defaultdict(list)
    seen = set()

    for row in rows:
        if row["model_name"] not in models:
            continue

        key = (
            row["prompt_id"],
            row["model_name"],
        )

        if key in seen:
            raise ValueError(
                f"Duplicate oracle candidate: {key}"
            )

        seen.add(key)

        if row["success"]:
            if not row["scored"]:
                raise ValueError(
                    "Oracle requires complete evaluations"
                )

            if (
                not valid_metric(row["score"])
                or row["score"] > 1
            ):
                raise ValueError(
                    "Invalid oracle quality score"
                )

        groups[row["prompt_id"]].append(row)

    expected = {
        (prompt_id, model)
        for prompt_id in expected_prompts
        for model in models
    }

    if seen != expected:
        raise ValueError(
            "Incomplete oracle candidate coverage"
        )

    def ranking(row):
        quality = (
            row["score"] if row["success"] else 0
        )

        latency = row["latency_ms"]

        if latency is None:
            latency = float("inf")

        return (
            -quality,
            not row["success"],
            latency,
            row["model_name"],
        )

    selected = []

    for prompt_id in sorted(groups):
        winner = min(
            groups[prompt_id],
            key=ranking,
        )

        selected.append(dict(winner))

    return selected


def oracle_summary(rows, allowed_models, name):
    from collections import Counter

    selected = oracle_select(
        rows,
        allowed_models,
    )

    tagged = [
        dict(row, policy=name)
        for row in selected
    ]

    report = summarize(
        tagged,
        ("policy",),
    )[0]

    counts = Counter(
        row["model_name"]
        for row in selected
    )

    report["model_selections"] = "; ".join(
        f"{model}={count}"
        for model, count in sorted(counts.items())
    )

    return report
LANGUAGE_POLICY = {
    "en": "gemma3_4b",
    "hi": "gemma3_4b",
    "ta": "qwen3_8b",
    "te": "qwen3_8b",
}


LANGUAGE_FORM_POLICY = {
    ("en", "english"): "gemma3_4b",
    ("hi", "native"): "qwen3_8b",
    ("hi", "romanized"): "gemma3_4b",
    ("hi", "codemixed"): "qwen3_8b",
    ("ta", "native"): "gemma3_4b",
    ("ta", "romanized"): "qwen3_8b",
    ("ta", "codemixed"): "qwen3_8b",
    ("te", "native"): "gemma3_4b",
    ("te", "romanized"): "qwen3_8b",
    ("te", "codemixed"): "qwen3_8b",
}


def rule_select(rows, policy, fields):
    if not rows or not policy or not fields:
        raise ValueError("Empty rule policy inputs")

    selected = {}
    expected_prompts = {
        row["prompt_id"] for row in rows
    }

    for row in rows:
        key = tuple(row[field] for field in fields)

        if len(key) == 1:
            key = key[0]

        if key not in policy:
            raise ValueError(f"Missing routing rule: {key}")

        target = policy[key]

        if row["model_name"] != target:
            continue

        prompt_id = row["prompt_id"]

        if prompt_id in selected:
            raise ValueError(
                f"Duplicate selected response: {prompt_id}"
            )

        selected[prompt_id] = dict(row)

    if set(selected) != expected_prompts:
        raise ValueError("Incomplete rule routing coverage")

    return [
        selected[prompt_id]
        for prompt_id in sorted(selected)
    ]


def rule_summary(rows, policy, fields, name):
    from collections import Counter

    selected = rule_select(rows, policy, fields)

    tagged = [
        dict(row, policy=name)
        for row in selected
    ]

    report = summarize(tagged, ("policy",))[0]

    counts = Counter(
        row["model_name"]
        for row in selected
    )

    report["model_selections"] = "; ".join(
        f"{model}={count}"
        for model, count in sorted(counts.items())
    )

    return report
def failure_flags(row):
    flags = []

    if not row["success"]:
        flags.append("technical_failure")
        return flags

    if row["truncated"]:
        flags.append("truncated_response")

    if not row["scored"]:
        flags.append("missing_evaluation")
        return flags

    if row["score"] == 0:
        flags.append("zero_quality")

    if row["score"] < 0.50:
        flags.append("low_quality")

    if row["language_fidelity"] < 0.50:
        flags.append("low_language_fidelity")

    return flags


def failure_details(rows):
    details = []

    for row in rows:
        flags = failure_flags(row)

        if not flags:
            continue

        details.append({
            "run_id": row["run_id"],
            "prompt_id": row["prompt_id"],
            "model_name": row["model_name"],
            "language": row["language"],
            "form": row["form"],
            "task": row["task"],
            "score": row["score"],
            "language_fidelity": row["language_fidelity"],
            "latency_ms": row["latency_ms"],
            "failure_flags": "; ".join(flags),
        })

    return details


def failure_summary(rows):
    categories = (
        "technical_failure",
        "zero_quality",
        "low_quality",
        "truncated_response",
        "low_language_fidelity",
        "missing_evaluation",
    )

    models = sorted({
        row["model_name"] for row in rows
    })

    reports = []

    for model in models:
        selected = [
            row for row in rows
            if row["model_name"] == model
        ]

        report = {
            "model_name": model,
            "requests": len(selected),
        }

        report.update({
            category: 0
            for category in categories
        })

        flagged = 0

        for row in selected:
            flags = failure_flags(row)

            if flags:
                flagged += 1

            for flag in flags:
                report[flag] += 1

        report["unique_flagged_responses"] = flagged

        report["flagged_rate_pct"] = round(
            100 * flagged / len(selected), 2
        )

        reports.append(report)

    return reports
def build_reports(rows, expected_models=EXPECTED_MODELS, local_models=None):
    overall_tradeoff = [
        dict(row, scope="all_models")
        for row in tradeoff_analysis(rows)
    ]

    if local_models is None:
        local_models = (
            "qwen3_8b",
            "gemma3_4b",
        )

    expected_models = tuple(expected_models)
    local_models = tuple(local_models)

    if not expected_models or not local_models:
        raise ValueError('Model groups must not be empty')

    if len(set(expected_models)) != len(expected_models):
        raise ValueError('Duplicate global models')

    if len(set(local_models)) != len(local_models):
        raise ValueError('Duplicate local models')

    if not set(local_models).issubset(expected_models):
        raise ValueError('Local models must belong to global models')

    if {row['model_name'] for row in rows} != set(expected_models):
        raise ValueError('Record models do not match expected models')

    if not set(EXPECTED_MODELS).issubset(expected_models):
        raise ValueError('Legacy baseline models are required')

    local_rows = [
        row for row in rows
        if row["model_name"] in local_models
    ]

    local_tradeoff = [
        dict(row, scope="local_models")
        for row in tradeoff_analysis(local_rows)
    ]

    oracle_policies = [
        ("always_gemini", ("gemini_flash_lite",)),
        ("always_qwen", ("qwen3_8b",)),
        ("always_gemma", ("gemma3_4b",)),
        ("local_oracle", local_models),
        ("global_oracle", expected_models),
    ]

    additional_policies = [
        ('always_' + model, (model,))
        for model in expected_models
        if model not in EXPECTED_MODELS
    ]
    oracle_policies[3:3] = additional_policies

    oracle_reports = [
        oracle_summary(rows, models, name)
        for name, models in oracle_policies
    ]

    rule_reports = [
        rule_summary(
            rows,
            LANGUAGE_POLICY,
            ("language",),
            "language_router",
        ),
        rule_summary(
            rows,
            LANGUAGE_FORM_POLICY,
            ("language", "form"),
            "language_form_router",
        ),
    ]

    return {
        "matched_details.csv": rows,
        "model_summary.csv": summarize(
            rows, ("model_name",)
        ),
        "language_summary.csv": summarize(
            rows, ("language", "model_name")
        ),
        "form_summary.csv": summarize(
            rows, ("form", "model_name")
        ),
        "language_form_summary.csv": summarize(
            rows, ("language", "form", "model_name")
        ),
        "task_summary.csv": summarize(
            rows, ("task", "model_name")
        ),
        "script_summary.csv": summarize(
            rows, ("script", "model_name")
        ),
        "tradeoff_summary.csv": (
            overall_tradeoff + local_tradeoff
        ),
        "oracle_summary.csv": oracle_reports,
        "rule_routing_summary.csv": rule_reports,
        "failure_summary.csv": failure_summary(rows),
        "failure_details.csv": failure_details(rows),
    }


def write_report_csv(path, rows, fieldnames=None):
    import csv

    path = Path(path)

    if fieldnames is None:
        if not rows:
            raise ValueError(
                "Fieldnames required for empty report"
            )

        fieldnames = list(rows[0].keys())

    with path.open(
        "x",
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)


def export_reports(rows, out_dir, expected_models=EXPECTED_MODELS, local_models=None):
    out_dir = Path(out_dir)
    reports = build_reports(rows, expected_models=expected_models, local_models=local_models)

    failure_fields = (
        "run_id",
        "prompt_id",
        "model_name",
        "language",
        "form",
        "task",
        "score",
        "language_fidelity",
        "latency_ms",
        "failure_flags",
    )

    out_dir.mkdir(
        parents=True,
        exist_ok=False,
    )

    counts = {}

    for filename, records in reports.items():
        fields = (
            failure_fields
            if filename == "failure_details.csv"
            else None
        )

        write_report_csv(
            out_dir / filename,
            records,
            fieldnames=fields,
        )

        counts[filename] = len(records)

    return counts