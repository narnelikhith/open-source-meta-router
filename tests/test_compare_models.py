import pytest

from src.compare_models import (
    summarize,
    dominates,
    tradeoff_analysis,
    oracle_select,
    oracle_summary,
    rule_select,
    rule_summary,
    failure_flags,
    failure_details,
    failure_summary,
)


def make_row(**changes):
    row = {
        "run_id": "test_run",
        "prompt_id": "INT001_en_english",
        "intent_id": "INT001",
        "model_name": "model_a",
        "repeat_index": 0,
        "language": "en",
        "form": "english",
        "script": "latin",
        "task": "chat",
        "difficulty": "easy",
        "success": True,
        "truncated": False,
        "finish_reason": "stop",
        "error_code": None,
        "latency_ms": 100,
        "input_tokens": 10,
        "output_tokens": 20,
        "cost_usd": 0.0,
        "scored": True,
        "score": 0.8,
        "language_fidelity": 1.0,
    }

    row.update(changes)
    return row


# -----------------------------------
# Summary tests
# -----------------------------------

def test_summary_basic():
    rows = [make_row()]
    result = summarize(rows, ("model_name",))[0]

    assert result["requests"] == 1
    assert result["successful"] == 1
    assert result["conditional_quality_pct"] == 80
    assert result["end_to_end_quality_pct"] == 80
    assert result["mean_latency_ms"] == 100


def test_summary_average_quality():
    rows = [
        make_row(score=0.8),
        make_row(score=0.6),
    ]

    result = summarize(rows, ("model_name",))[0]

    assert result["conditional_quality_pct"] == 70


def test_summary_missing_evaluation():
    rows = [
        make_row(),
        make_row(
            scored=False,
            score=None,
            language_fidelity=None,
        ),
    ]

    result = summarize(rows, ("model_name",))[0]

    assert result["missing_evaluations"] == 1
    assert result["evaluation_coverage_pct"] == 50
    assert result["conditional_quality_pct"] == 80
    assert result["end_to_end_quality_pct"] is None


def test_summary_technical_failure():
    rows = [
        make_row(),
        make_row(
            success=False,
            scored=False,
            score=None,
            language_fidelity=None,
            error_code="TEST_ERROR",
        ),
    ]

    result = summarize(rows, ("model_name",))[0]

    assert result["failed"] == 1
    assert result["success_rate_pct"] == 50
    assert result["conditional_quality_pct"] == 80
    assert result["end_to_end_quality_pct"] == 40


def test_summary_unknown_cost():
    result = summarize(
        [make_row(cost_usd=None)],
        ("model_name",),
    )[0]

    assert result["unknown_cost_count"] == 1
    assert result["known_cost_subtotal_usd"] is None


def test_summary_zero_cost():
    result = summarize(
        [make_row(cost_usd=0.0)],
        ("model_name",),
    )[0]

    assert result["known_cost_count"] == 1
    assert result["known_cost_subtotal_usd"] == 0


def test_summary_empty_rows():
    with pytest.raises(ValueError):
        summarize([], ("model_name",))


def test_summary_empty_group_fields():
    with pytest.raises(ValueError):
        summarize([make_row()], ())


# -----------------------------------
# Pareto dominance tests
# -----------------------------------

def make_tradeoff(quality, latency, tokens):
    return {
        "quality_pct": quality,
        "mean_latency_ms": latency,
        "mean_total_tokens": tokens,
    }


def test_dominance_clear_winner():
    a = make_tradeoff(90, 100, 30)
    b = make_tradeoff(80, 200, 50)

    assert dominates(a, b)
    assert not dominates(b, a)


def test_dominance_equal_models():
    a = make_tradeoff(80, 100, 30)
    b = make_tradeoff(80, 100, 30)

    assert not dominates(a, b)
    assert not dominates(b, a)


def test_dominance_tradeoff():
    a = make_tradeoff(90, 200, 50)
    b = make_tradeoff(80, 100, 30)

    assert not dominates(a, b)
    assert not dominates(b, a)


def test_dominance_invalid_metric():
    a = make_tradeoff(90, None, 30)
    b = make_tradeoff(80, 100, 40)

    with pytest.raises(ValueError):
        dominates(a, b)


def test_tradeoff_analysis():
    rows = [
        make_row(
            model_name="model_a",
            score=0.9,
            latency_ms=100,
        ),
        make_row(
            model_name="model_b",
            score=0.8,
            latency_ms=200,
        ),
    ]

    results = {
        row["model_name"]: row
        for row in tradeoff_analysis(rows)
    }

    assert results["model_a"]["pareto_optimal"]
    assert not results["model_b"]["pareto_optimal"]


def test_tradeoff_missing_tokens():
    rows = [make_row(input_tokens=None)]

    with pytest.raises(ValueError):
        tradeoff_analysis(rows)


# -----------------------------------
# Oracle tests
# -----------------------------------

def test_oracle_highest_quality():
    rows = [
        make_row(model_name="model_a", score=0.7),
        make_row(model_name="model_b", score=0.9),
    ]

    selected = oracle_select(
        rows,
        ("model_a", "model_b"),
    )

    assert len(selected) == 1
    assert selected[0]["model_name"] == "model_b"


def test_oracle_latency_tiebreak():
    rows = [
        make_row(
            model_name="model_a",
            latency_ms=200,
        ),
        make_row(
            model_name="model_b",
            latency_ms=100,
        ),
    ]

    selected = oracle_select(
        rows,
        ("model_a", "model_b"),
    )

    assert selected[0]["model_name"] == "model_b"


def test_oracle_deterministic_tiebreak():
    rows = [
        make_row(model_name="model_b"),
        make_row(model_name="model_a"),
    ]

    selected = oracle_select(
        rows,
        ("model_a", "model_b"),
    )

    assert selected[0]["model_name"] == "model_a"


def test_oracle_missing_evaluation():
    rows = [
        make_row(
            scored=False,
            score=None,
            language_fidelity=None,
        )
    ]

    with pytest.raises(ValueError):
        oracle_select(rows, ("model_a",))


def test_oracle_missing_candidate():
    with pytest.raises(ValueError):
        oracle_select(
            [make_row()],
            ("model_a", "model_b"),
        )


def test_oracle_duplicate_candidate():
    with pytest.raises(ValueError):
        oracle_select(
            [make_row(), make_row()],
            ("model_a",),
        )


def test_oracle_summary():
    report = oracle_summary(
        [make_row()],
        ("model_a",),
        "test_oracle",
    )

    assert report["policy"] == "test_oracle"
    assert report["requests"] == 1
    assert report["model_selections"] == "model_a=1"


# -----------------------------------
# Rule routing tests
# -----------------------------------

def test_rule_select():
    rows = [
        make_row(model_name="model_a"),
        make_row(model_name="model_b"),
    ]

    selected = rule_select(
        rows,
        {"en": "model_b"},
        ("language",),
    )

    assert len(selected) == 1
    assert selected[0]["model_name"] == "model_b"


def test_rule_missing_policy():
    with pytest.raises(ValueError):
        rule_select(
            [make_row()],
            {"hi": "model_a"},
            ("language",),
        )


def test_rule_missing_model():
    with pytest.raises(ValueError):
        rule_select(
            [make_row()],
            {"en": "model_b"},
            ("language",),
        )


def test_rule_summary():
    report = rule_summary(
        [make_row()],
        {"en": "model_a"},
        ("language",),
        "test_rule",
    )

    assert report["requests"] == 1
    assert report["policy"] == "test_rule"


# -----------------------------------
# Failure classification tests
# -----------------------------------

def test_failure_clean_response():
    assert failure_flags(make_row()) == []


def test_failure_technical():
    row = make_row(
        success=False,
        scored=False,
        score=None,
    )

    assert failure_flags(row) == [
        "technical_failure"
    ]


def test_failure_zero_quality():
    flags = failure_flags(
        make_row(score=0)
    )

    assert "zero_quality" in flags
    assert "low_quality" in flags


def test_failure_truncated():
    flags = failure_flags(
        make_row(truncated=True)
    )

    assert "truncated_response" in flags


def test_failure_low_language_fidelity():
    flags = failure_flags(
        make_row(language_fidelity=0.4)
    )

    assert "low_language_fidelity" in flags


def test_failure_threshold_boundary():
    flags = failure_flags(
        make_row(
            score=0.5,
            language_fidelity=0.5,
        )
    )

    assert flags == []


def test_failure_missing_evaluation():
    flags = failure_flags(
        make_row(
            scored=False,
            score=None,
            language_fidelity=None,
        )
    )

    assert "missing_evaluation" in flags


def test_failure_details():
    rows = [
        make_row(),
        make_row(score=0),
    ]

    details = failure_details(rows)

    assert len(details) == 1
    assert "zero_quality" in details[0]["failure_flags"]


def test_failure_summary_no_double_counting():
    rows = [
        make_row(),
        make_row(
            score=0,
            language_fidelity=0,
            truncated=True,
        ),
    ]

    result = failure_summary(rows)[0]

    assert result["requests"] == 2
    assert result["zero_quality"] == 1
    assert result["low_quality"] == 1
    assert result["truncated_response"] == 1
    assert result["low_language_fidelity"] == 1
    assert result["unique_flagged_responses"] == 1
    assert result["flagged_rate_pct"] == 50
from src.compare_models import match_records

def make_prompt(**changes):
    row = {
        "intent_id": "INT001",
        "prompt_id": "INT001_en_english",
        "language": "en",
        "form": "english",
        "task": "chat",
        "difficulty": "easy",
        "text": "How are you?",
    }

    row.update(changes)
    return row

def make_result(**changes):
    row = {
        "run_id": "test_run",
        "prompt_id": "INT001_en_english",
        "model_name": "model_a",
        "repeat_index": 0,
        "raw_output": "I am doing well.",
        "error_code": None,
        "finish_reason": "stop",
        "latency_ms": 100,
        "input_tokens": 10,
        "output_tokens": 20,
        "cost_usd": 0.0,
    }

    row.update(changes)
    return row

def make_score(**changes):
    row = {
        "run_id": "test_run",
        "prompt_id": "INT001_en_english",
        "model_name": "model_a",
        "repeat_index": 0,
        "scorer": "test_judge",
        "scorer_version": "test_model",
        "scoring_prompt_version": "v1",
        "rubric_version": "1.0",
        "score": 1.0,
        "language_fidelity": 1.0,
        "component_scores": {
            "correctness": 30,
            "relevance_instruction": 25,
            "language": 15,
            "script": 5,
            "completeness": 15,
            "clarity": 10,
        },
        "rationale": "Correct and complete response.",
    }

    row.update(changes)
    return row

def match_test_data(
    prompts=None, results=None,
    scores=None, **kwargs
):
    return match_records(
        [make_prompt()] if prompts is None else prompts,
        [make_result()] if results is None else results,
        [make_score()] if scores is None else scores,
        expected_models=("model_a",),
        **kwargs,
    )

# -----------------------------------
# Record matching tests
# -----------------------------------

def test_match_valid_records():
    rows = match_test_data()

    assert len(rows) == 1
    assert rows[0]["success"]
    assert rows[0]["scored"]
    assert rows[0]["score"] == 1.0
    assert rows[0]["script"] == "latin"

def test_match_duplicate_prompt():
    with pytest.raises(ValueError):
        match_test_data(
            prompts=[make_prompt(), make_prompt()]
        )

def test_match_duplicate_result():
    with pytest.raises(ValueError):
        match_test_data(
            results=[make_result(), make_result()]
        )

def test_match_duplicate_score():
    with pytest.raises(ValueError):
        match_test_data(
            scores=[make_score(), make_score()]
        )

def test_match_unknown_prompt():
    with pytest.raises(ValueError):
        match_test_data(
            results=[
                make_result(prompt_id="unknown")
            ]
        )

def test_match_unexpected_model():
    with pytest.raises(ValueError):
        match_test_data(
            results=[
                make_result(model_name="model_b")
            ]
        )

def test_match_wrong_score_run():
    with pytest.raises(ValueError):
        match_test_data(
            scores=[
                make_score(run_id="wrong_run")
            ]
        )

def test_match_duplicate_pair_across_runs():
    with pytest.raises(ValueError):
        match_test_data(
            results=[
                make_result(),
                make_result(run_id="another_run"),
            ]
        )

def test_match_nonzero_repeat():
    with pytest.raises(ValueError):
        match_test_data(
            results=[
                make_result(repeat_index=1)
            ]
        )

def test_match_missing_score_strict():
    with pytest.raises(ValueError):
        match_test_data(scores=[])

def test_match_missing_score_allowed():
    rows = match_test_data(
        scores=[],
        allow_missing_scores=True,
    )

    assert len(rows) == 1
    assert rows[0]["success"]
    assert not rows[0]["scored"]
    assert rows[0]["score"] is None

def test_match_failed_response():
    rows = match_test_data(
        results=[
            make_result(
                raw_output=None,
                error_code="TEST_ERROR",
            )
        ],
        scores=[],
    )

    assert not rows[0]["success"]
    assert not rows[0]["scored"]

def test_match_empty_response():
    rows = match_test_data(
        results=[
            make_result(raw_output="   ")
        ],
        scores=[],
    )

    assert not rows[0]["success"]

def test_match_score_on_failed_response():
    with pytest.raises(ValueError):
        match_test_data(
            results=[
                make_result(
                    raw_output=None,
                    error_code="TEST_ERROR",
                )
            ]
        )

def test_match_truncated_response():
    rows = match_test_data(
        results=[
            make_result(finish_reason="length")
        ]
    )

    assert rows[0]["success"]
    assert rows[0]["truncated"]

# -----------------------------------
# Token validation tests
# -----------------------------------

@pytest.mark.parametrize(
    "value",
    [-1, True, 1.5, "10"],
)
def test_match_invalid_input_tokens(value):
    with pytest.raises(ValueError):
        match_test_data(
            results=[
                make_result(input_tokens=value)
            ]
        )

def test_match_unknown_tokens():
    rows = match_test_data(
        results=[
            make_result(
                input_tokens=None,
                output_tokens=None,
            )
        ]
    )

    assert rows[0]["input_tokens"] is None
    assert rows[0]["output_tokens"] is None

# -----------------------------------
# Judge score validation tests
# -----------------------------------

@pytest.mark.parametrize(
    "value",
    [-0.1, 1.1, True, "1.0", float("nan")],
)
def test_match_invalid_score(value):
    with pytest.raises(ValueError):
        match_test_data(
            scores=[make_score(score=value)]
        )

def test_match_inconsistent_score():
    with pytest.raises(ValueError):
        match_test_data(
            scores=[make_score(score=0.8)]
        )

def test_match_inconsistent_fidelity():
    with pytest.raises(ValueError):
        match_test_data(
            scores=[
                make_score(language_fidelity=0.5)
            ]
        )

def test_match_missing_components():
    with pytest.raises(ValueError):
        match_test_data(
            scores=[
                make_score(component_scores={})
            ]
        )

def test_match_component_out_of_range():
    score = make_score()
    score["component_scores"]["correctness"] = 31

    with pytest.raises(ValueError):
        match_test_data(scores=[score])

def test_match_boolean_component():
    score = make_score()
    score["component_scores"]["clarity"] = True

    with pytest.raises(ValueError):
        match_test_data(scores=[score])

def test_match_empty_rationale():
    with pytest.raises(ValueError):
        match_test_data(
            scores=[make_score(rationale="")]
        )

def test_match_empty_judge_version():
    with pytest.raises(ValueError):
        match_test_data(
            scores=[make_score(scorer_version="")]
        )

def test_match_mixed_judge_versions():
    prompts = [
        make_prompt(),
        make_prompt(
            intent_id="INT002",
            prompt_id="INT002_en_english",
            text="What is your name?",
        ),
    ]

    results = [
        make_result(),
        make_result(
            prompt_id="INT002_en_english"
        ),
    ]

    scores = [
        make_score(),
        make_score(
            prompt_id="INT002_en_english",
            rubric_version="2.0",
        ),
    ]

    with pytest.raises(ValueError):
        match_test_data(
            prompts=prompts,
            results=results,
            scores=scores,
        )
import csv

from src.compare_models import (
    write_report_csv,
    export_reports,
)

def test_csv_basic_export(tmp_path):
    path = tmp_path / "report.csv"

    rows = [
        {"model": "model_a", "score": 0.8},
        {"model": "model_b", "score": 0.9},
    ]

    write_report_csv(path, rows)

    with path.open(
            encoding="utf-8-sig",
            newline="",
    ) as handle:
        saved = list(csv.DictReader(handle))

    assert len(saved) == 2
    assert saved[0]["model"] == "model_a"
    assert saved[0]["score"] == "0.8"
    assert saved[1]["score"] == "0.9"

def test_csv_unicode_preservation(tmp_path):
    path = tmp_path / "unicode.csv"

    rows = [
        {"text": "తెలుగు"},
        {"text": "தமிழ்"},
        {"text": "हिन्दी"},
    ]

    write_report_csv(path, rows)

    with path.open(
            encoding="utf-8-sig",
            newline="",
    ) as handle:
        saved = list(csv.DictReader(handle))

    assert saved == rows

def test_csv_utf8_bom(tmp_path):
    path = tmp_path / "encoding.csv"

    write_report_csv(path, [{"value": 1}])

    assert path.read_bytes().startswith(
        b"\xef\xbb\xbf"
    )

def test_csv_prevents_overwrite(tmp_path):
    path = tmp_path / "existing.csv"

    write_report_csv(path, [{"value": 1}])

    original = path.read_bytes()

    with pytest.raises(FileExistsError):
        write_report_csv(path, [{"value": 2}])

    assert path.read_bytes() == original

def test_csv_empty_with_headers(tmp_path):
    path = tmp_path / "empty.csv"

    write_report_csv(
        path,
        [],
        fieldnames=("model", "score"),
    )

    with path.open(
            encoding="utf-8-sig",
            newline="",
    ) as handle:
        reader = csv.DictReader(handle)

        assert reader.fieldnames == [
            "model",
            "score",
        ]

        assert list(reader) == []

def test_csv_empty_without_headers(tmp_path):
    path = tmp_path / "invalid.csv"

    with pytest.raises(ValueError):
        write_report_csv(path, [])

    assert not path.exists()

def test_csv_missing_value(tmp_path):
    path = tmp_path / "missing.csv"

    write_report_csv(
        path,
        [{"cost": None}],
    )

    with path.open(
            encoding="utf-8-sig",
            newline="",
    ) as handle:
        saved = list(csv.DictReader(handle))

    assert saved[0]["cost"] == ""

def test_csv_special_characters(tmp_path):
    path = tmp_path / "special.csv"

    rows = [
        {"text": 'Hello, "world"\nNext line'}
    ]

    write_report_csv(path, rows)

    with path.open(
            encoding="utf-8-sig",
            newline="",
    ) as handle:
        saved = list(csv.DictReader(handle))

    assert saved == rows

def test_export_reports_creates_files(
    tmp_path,
    monkeypatch,
):
    reports = {
        "model_summary.csv": [
            {"model_name": "model_a"}
        ],
        "failure_details.csv": [],
    }

    monkeypatch.setattr(
        "src.compare_models.build_reports",
        lambda rows, **kwargs: reports,
    )

    out_dir = tmp_path / "reports"

    counts = export_reports([], out_dir)

    assert counts == {
        "model_summary.csv": 1,
        "failure_details.csv": 0,
    }

    assert (
            out_dir / "model_summary.csv"
    ).is_file()

    assert (
            out_dir / "failure_details.csv"
    ).is_file()

def test_export_reports_existing_directory(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        "src.compare_models.build_reports",
        lambda rows, **kwargs: {},
    )

    out_dir = tmp_path / "reports"
    out_dir.mkdir()

    existing = out_dir / "existing.txt"

    existing.write_text(
        "preserve this file",
        encoding="utf-8",
    )

    with pytest.raises(FileExistsError):
        export_reports([], out_dir)

    assert existing.read_text(
        encoding="utf-8"
    ) == "preserve this file"


# Four-model comparative analysis tests

FOUR_MODELS = (
    'gemini_flash_lite',
    'qwen3_8b',
    'gemma3_4b',
    'gemma4_e4b',
)


@pytest.fixture
def four_model_rows():
    return [
        make_row(model_name=model, score=score, latency_ms=latency)
        for model, score, latency in zip(
            FOUR_MODELS,
            (1.0, 0.8, 0.7, 0.95),
            (50, 200, 100, 300),
        )
    ]


from src.compare_models import build_reports


def test_four_model_reports(four_model_rows):
    reports = build_reports(four_model_rows, FOUR_MODELS, FOUR_MODELS[1:])
    assert len(reports) == 12
    assert len(reports['model_summary.csv']) == 4
    assert len(reports['matched_details.csv']) == 4


def test_four_model_baseline(four_model_rows):
    reports = build_reports(four_model_rows, FOUR_MODELS, FOUR_MODELS[1:])
    policies = {r['policy']: r for r in reports['oracle_summary.csv']}
    assert len(policies) == 6
    assert policies['always_gemma4_e4b']['conditional_quality_pct'] == 95


def test_four_model_local_oracle(four_model_rows):
    result = oracle_summary(four_model_rows, FOUR_MODELS[1:], 'local_oracle')
    assert result['conditional_quality_pct'] == 95
    assert result['model_selections'] == 'gemma4_e4b=1'


def test_four_model_global_oracle(four_model_rows):
    result = oracle_summary(four_model_rows, FOUR_MODELS, 'global_oracle')
    assert result['conditional_quality_pct'] == 100
    assert result['model_selections'] == 'gemini_flash_lite=1'


def test_four_model_global_pareto(four_model_rows):
    reports = build_reports(four_model_rows, FOUR_MODELS, FOUR_MODELS[1:])
    rows = [r for r in reports['tradeoff_summary.csv'] if r['scope'] == 'all_models']
    assert {r['model_name'] for r in rows} == set(FOUR_MODELS)
    assert [r['model_name'] for r in rows if r['pareto_optimal']] == ['gemini_flash_lite']


def test_four_model_local_pareto(four_model_rows):
    reports = build_reports(four_model_rows, FOUR_MODELS, FOUR_MODELS[1:])
    rows = [r for r in reports['tradeoff_summary.csv'] if r['scope'] == 'local_models']
    assert {r['model_name'] for r in rows} == set(FOUR_MODELS[1:])
    assert all(r['pareto_optimal'] for r in rows)


def test_four_model_legacy_compatibility(four_model_rows):
    reports = build_reports(four_model_rows[:3])
    assert len(reports['model_summary.csv']) == 3
    assert len(reports['oracle_summary.csv']) == 5
    assert len(reports['tradeoff_summary.csv']) == 5


def test_four_model_export_forwarding(tmp_path, monkeypatch, four_model_rows):
    def fake_build(rows, expected_models, local_models):
        assert rows == four_model_rows
        assert expected_models == FOUR_MODELS
        assert local_models == FOUR_MODELS[1:]
        return {'model_summary.csv': [{'model_name': 'gemma4_e4b'}]}
    monkeypatch.setattr('src.compare_models.build_reports', fake_build)
    counts = export_reports(four_model_rows, tmp_path / 'reports', FOUR_MODELS, FOUR_MODELS[1:])
    assert counts == {'model_summary.csv': 1}


def test_four_model_invalid_configuration(four_model_rows):
    with pytest.raises(ValueError, match='Local models must belong'):
        build_reports(four_model_rows, FOUR_MODELS, ('unknown_model',))


def test_four_model_duplicate_configuration(four_model_rows):
    with pytest.raises(ValueError, match='Duplicate global models'):
        build_reports(four_model_rows, FOUR_MODELS + (FOUR_MODELS[0],), FOUR_MODELS[1:])
