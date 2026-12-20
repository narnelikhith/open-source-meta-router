import json
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
import router_proto as rp  # noqa: E402

TE = "భారతదేశ రాజధాని ఏది?"
TA = "இந்தியாவின் தலைநகரம் எது?"
HI = "भारत की राजधानी क्या है?"


def ok(**kw):
    base = {"run_id": "test_run", "error_code": None, "raw_output": "answer", "finish_reason": "stop",
            "latency_ms": 100, "cost_usd": None}
    base.update(kw)
    return base


@pytest.mark.parametrize("text,expected", [
    (TE, "te"), (TA, "ta"), (HI, "hi"),
    ("What is the capital?", "latin"),
    ("Bharatadesha rajadhani edi?", "latin"),
    ("ok " + TE, "te"),
    ("123 ?!", "unknown"),
    ("", "unknown"),
])
def test_detect_script(text, expected):
    assert rp.detect_script(text) == expected


def test_chooser_uses_map_and_default():
    choose = rp.make_chooser({"te": "local"}, "cloud")
    assert choose(TE) == "local"
    assert choose("What is the capital?") == "cloud"
    assert choose("") == "cloud"


@pytest.mark.parametrize("record,expected", [
    (ok(), True),
    (ok(error_code="429"), False),
    (ok(raw_output=""), False),
    (ok(raw_output="   \n"), False),
    (ok(raw_output=None), False),
])
def test_is_success(record, expected):
    assert rp.is_success(record) is expected


@pytest.mark.parametrize("record,expected", [
    (ok(finish_reason="length"), True),
    (ok(finish_reason="FinishReason.MAX_TOKENS"), True),
    (ok(finish_reason="stop"), False),
    (ok(finish_reason=None), False),
    (ok(finish_reason="length", error_code="500"), False),
])
def test_is_truncated(record, expected):
    assert rp.is_truncated(record) is expected


def test_summarize_mixed_rows():
    rows = [
        ok(latency_ms=100, cost_usd=0.0),
        ok(latency_ms=300, finish_reason="length"),
        ok(error_code="500", raw_output=None, latency_ms=999),
    ]
    s = rp.summarize(rows)
    assert s["requests"] == 3
    assert s["success_rate"] == 0.667
    assert s["truncated"] == 1
    assert s["mean_final_attempt_latency_ms"] == 200
    assert s["known_cost_usd"] == 0
    assert s["unknown_cost_records"] == 2


def test_unknown_cost_is_not_zero():
    assert rp.summarize([ok()])["unknown_cost_records"] == 1
    assert rp.summarize([ok()])["known_cost_usd"] is None


def test_summarize_empty():
    s = rp.summarize([])
    assert s["requests"] == 0
    assert s["success_rate"] is None
    assert s["mean_final_attempt_latency_ms"] is None


def test_replay_counts_missing_and_ignores_repeats():
    prompts = [{"prompt_id": "P1", "text": "What?"}, {"prompt_id": "P2", "text": TE}]
    results = [
        dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=0),
        dict(ok(), prompt_id="P2", model_name="local", repeat_index=1),
    ]
    summary, missing = rp.replay(prompts, results, rp.make_chooser({"te": "local"}, "cloud"))
    assert summary["requests"] == 1
    assert missing == 1


def test_replay_full_match():
    prompts = [{"prompt_id": "P1", "text": "What?"}, {"prompt_id": "P2", "text": TE}]
    results = [
        dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=0),
        dict(ok(), prompt_id="P2", model_name="local", repeat_index=0),
    ]
    summary, missing = rp.replay(prompts, results, rp.make_chooser({"te": "local"}, "cloud"))
    assert summary["requests"] == 2 and missing == 0


def test_load_jsonl_utf8_and_blank_lines(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text(json.dumps({"text": TE}, ensure_ascii=False) + "\n\n", encoding="utf-8")
    assert rp.load_jsonl(str(p)) == [{"text": TE}]


def test_cli_end_to_end(tmp_path):
    prompts = tmp_path / "p.jsonl"
    results = tmp_path / "r.jsonl"
    prompts.write_text(
        json.dumps({"prompt_id": "P1", "text": "What?"}) + "\n"
        + json.dumps({"prompt_id": "P2", "text": TE}, ensure_ascii=False) + "\n",
        encoding="utf-8")
    rows = [dict(ok(), prompt_id=pid, model_name=m, repeat_index=0)
            for pid in ("P1", "P2") for m in ("cloud", "local")]
    results.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(SRC / "router_proto.py"), "--prompts", str(prompts),
         "--results", str(results), "--default", "cloud", "--map", "te=local"],
        capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert "rule_router" in out and "always_cloud" in out and "always_local" in out
    assert "missing=0" in out


@pytest.mark.parametrize("value,expected", [(0, True), (100, True), (1.5, True), (True, False), (False, False), (-1, False), (float("nan"), False), (float("inf"), False), (None, False), ("100", False)])
def test_valid_metric(value, expected):
    assert rp.valid_metric(value) is expected


@pytest.mark.parametrize("repeat", [0, 1])
def test_replay_rejects_duplicate_results(repeat):
    row = dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=repeat)
    with pytest.raises(ValueError, match="Duplicate result key"):
        rp.replay([], [row, dict(row)], lambda text: "cloud")


@pytest.mark.parametrize("second_text", ["What?", "Different question"])
def test_replay_rejects_duplicate_prompts(second_text):
    prompts = [dict(prompt_id="P1", text="What?"), dict(prompt_id="P1", text=second_text)]
    with pytest.raises(ValueError, match="Duplicate prompt ID"):
        rp.replay(prompts, [], lambda text: "cloud")


@pytest.mark.parametrize("values,expected", [([100, 200, 900], 200), ([100, 300], 200), ([100], 100), ([], None)])
def test_median_latency(values, expected):
    rows = [ok(latency_ms=v) for v in values]
    assert rp.summarize(rows)["median_final_attempt_latency_ms"] == expected


@pytest.mark.parametrize("text,expected", [(chr(0x0C66), "unknown"), (chr(0x0964), "unknown"), (chr(0x0C15)+chr(0x0915), "unknown"), (chr(0x0C15)+"a", "unknown"), (chr(0x4E2D), "unknown"), (chr(0x0D15), "unknown")])
def test_script_edge_cases(text, expected):
    assert rp.detect_script(text) == expected


@pytest.mark.parametrize("items,default,error", [([], "missing", "Unknown default model"), (["te=missing"], "cloud", "Unknown mapped model"), (["xx=local"], "cloud", "Unknown script"), (["te=local", "te=cloud"], "cloud", "Duplicate script mapping"), (["te"], "cloud", "Invalid mapping"), (["te=local=cloud"], "cloud", "Invalid mapping")])
def test_invalid_policy(items, default, error):
    with pytest.raises(ValueError, match=error):
        rp.validate_policy(items, default, ["cloud", "local"])


def test_valid_policy():
    assert rp.validate_policy(["te=local"], "cloud", ["cloud", "local"]) == {"te": "local"}


@pytest.mark.parametrize("content,error", [("{broken", "Invalid JSON"), ("[]", "Expected JSON object"), ("null", "Expected JSON object"), ("123", "Expected JSON object"), ("true", "Expected JSON object")])
def test_invalid_jsonl(tmp_path, content, error):
    p = tmp_path / "invalid.jsonl"
    p.write_text("{}\n" + content + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=error) as exc:
        rp.load_jsonl(p)
    assert "line 2" in str(exc.value)


@pytest.mark.parametrize("row", [{}, dict(prompt_id=None, text="Question"), dict(prompt_id="P1", text="   "), []])
def test_invalid_prompt_record(row):
    with pytest.raises(ValueError, match="Invalid prompt"):
        rp.validate_prompt(row)


@pytest.mark.parametrize("field,value", [("prompt_id", None), ("model_name", " "), ("repeat_index", -1), ("repeat_index", True), ("latency_ms", -1), ("cost_usd", False), ("raw_output", 123), ("error_code", 500), ("finish_reason", [])])
def test_invalid_result_record(field, value):
    row = dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=0)
    row[field] = value
    with pytest.raises(ValueError, match="Invalid result field"):
        rp.validate_result(row)


def test_missing_result_field():
    row = dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=0)
    del row["error_code"]
    with pytest.raises(ValueError, match="Invalid result field: error_code"):
        rp.validate_result(row)


def test_mixed_run_ids():
    rows = [dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=0, run_id="run1"), dict(ok(), prompt_id="P2", model_name="cloud", repeat_index=0, run_id="run2")]
    with pytest.raises(ValueError, match="Mixed experimental run IDs"):
        rp.replay([], rows, lambda text: "cloud")


@pytest.mark.parametrize("run_id", [None, "", "   ", 123])
def test_invalid_run_id(run_id):
    row = dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=0, run_id=run_id)
    with pytest.raises(ValueError, match="Invalid or missing run ID"):
        rp.replay([], [row], lambda text: "cloud")


def test_missing_run_id():
    row = dict(ok(), prompt_id="P1", model_name="cloud", repeat_index=0)
    del row["run_id"]
    with pytest.raises(ValueError, match="Invalid or missing run ID"):
        rp.replay([], [row], lambda text: "cloud")


def coverage_fixture():
    prompts = [dict(prompt_id=pid, text=pid) for pid in ("P1", "P2")]
    models = ["cloud", "local"]
    rows = [dict(ok(), prompt_id=p["prompt_id"], model_name=m, repeat_index=0) for p in prompts for m in models]
    return prompts, rows, models


def test_complete_coverage():
    assert rp.validate_coverage(*coverage_fixture()) == 4


def test_missing_coverage():
    p, r, m = coverage_fixture()
    with pytest.raises(ValueError, match="missing=1"):
        rp.validate_coverage(p, r[:-1], m)


def test_unexpected_coverage():
    p, r, m = coverage_fixture()
    r.append(dict(r[0], prompt_id="P3"))
    with pytest.raises(ValueError, match="unexpected=1"):
        rp.validate_coverage(p, r, m)


def test_empty_prompt_coverage():
    with pytest.raises(ValueError, match="Empty prompts or models"):
        rp.validate_coverage([], [], ["cloud"])


def test_empty_model_coverage():
    p, r, m = coverage_fixture()
    with pytest.raises(ValueError, match="Empty prompts or models"):
        rp.validate_coverage(p, [], [])


def test_repeat_does_not_replace_missing_coverage():
    p, r, m = coverage_fixture()
    r[-1]["repeat_index"] = 1
    with pytest.raises(ValueError, match="missing=1"):
        rp.validate_coverage(p, r, m)
