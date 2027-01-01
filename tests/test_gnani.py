"""Offline adapter and credit-control regressions. No live API requests."""
import copy
import json
import sys

import httpx
import pytest

from src import run_sweep as runner


@pytest.fixture
def setup(monkeypatch):
    config = runner.load_config(runner.ROOT / "configs/gnani_pilot.yaml")
    monkeypatch.setenv("GNANI_API_KEY", "fake-unit-test-key")
    return config["models"][0], config["defaults"]


def response_body():
    return {
        "model": "evon-v3.5",
        "choices": [{"message": {"content": "నమస్కారం", "reasoning": "not output"},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 128, "completion_tokens": 178,
                  "total_tokens": 306, "completion_tokens_details": {"reasoning_tokens": 170}},
    }


def mock_post(monkeypatch, body=None, status=200):
    calls = []
    def fake(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(status, json=body if body is not None else response_body(),
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(runner.httpx, "post", fake)
    return calls


def test_dispatch_and_exact_request(monkeypatch, setup):
    model, defaults = setup
    calls = mock_post(monkeypatch)
    record = runner.execute(model, defaults, {"prompt_id":"p", "text":"Hello"}, "r", 0)
    url, args = calls[0]
    assert url == runner.GNANI_URL
    assert args == {
        "headers": {"X-API-Key-ID": "fake-unit-test-key"},
        "json": {"model":"evon-v3.5", "messages":[{"role":"user","content":"Hello"}],
                 "temperature":0.0, "max_tokens":256, "reasoning_effort":"none", "stream":False},
        "timeout":60, "follow_redirects":False,
    }
    assert record["raw_output"] == "నమస్కారం"
    assert record["input_tokens"] == 128 and record["output_tokens"] == 178
    assert record["cost_usd"] is None and record["time_to_first_token_ms"] is None
    assert record["provider"] == "gnani" and record["model_version"] == "evon-v3.5"
    assert record["latency_ms"] >= 0 and record["error_code"] is None
    assert "fake-unit-test-key" not in json.dumps(record)
    assert "not output" not in json.dumps(record)


@pytest.mark.parametrize("effort", ["minimal", "low", "medium", "high"])
def test_reasoning_setting(monkeypatch, setup, effort):
    model, defaults = setup
    calls = mock_post(monkeypatch)
    prompt = {"prompt_id":"p", "text":"Hello"}
    old = runner.build_hash(model, defaults, prompt)
    model["reasoning_effort"] = effort
    assert old != runner.build_hash(model, defaults, prompt)
    runner.run_gnani(model, defaults, prompt["text"])
    assert calls[0][1]["json"]["reasoning_effort"] == effort


@pytest.mark.parametrize("changes", [
    {"base_url":"https://elsewhere.invalid/v1"}, {"api_key_env":"OPENAI_API_KEY"},
    {"model_id":"other"}, {"execution":"local"}, {"billing_mode":"local"},
    {"reasoning_effort":"auto"}, {"max_requests":0}, {"max_requests":True},
])
def test_invalid_config_no_request(monkeypatch, setup, changes):
    model, defaults = setup
    calls = mock_post(monkeypatch)
    model.update(changes)
    with pytest.raises(ValueError):
        runner.run_gnani(model, defaults, "Hello")
    assert calls == []


@pytest.mark.parametrize("key", [None, "", "your_new_key_here", "bad key"])
def test_invalid_key_no_request(monkeypatch, setup, key):
    model, defaults = setup
    if key is None:
        monkeypatch.delenv("GNANI_API_KEY")
    else:
        monkeypatch.setenv("GNANI_API_KEY", key)
    calls = mock_post(monkeypatch)
    with pytest.raises(ValueError):
        runner.run_gnani(model, defaults, "Hello")
    assert not calls


@pytest.mark.parametrize("status", [301, 400, 401, 402, 403, 429, 503])
def test_http_errors_no_retry(monkeypatch, setup, status):
    model, defaults = setup
    calls = mock_post(monkeypatch, status=status)
    row = runner.execute(model, defaults, {"prompt_id":"p","text":"Hello"}, "r", 0)
    assert row["error_code"] == str(status)
    assert row["raw_output"] is None and row["cost_usd"] is None
    assert len(calls) == 1 and row["retry_count"] == 0


def test_timeout_no_retry(monkeypatch, setup):
    model, defaults = setup
    calls = []
    def fail(*args, **kwargs):
        calls.append(1)
        raise httpx.ReadTimeout("mock timeout")
    monkeypatch.setattr(runner.httpx, "post", fail)
    row = runner.execute(model, defaults, {"prompt_id":"p","text":"Hello"}, "r", 0)
    assert len(calls) == 1 and row["error_code"] == "ReadTimeout"


def test_missing_usage_is_unknown(monkeypatch, setup):
    model, defaults = setup
    body = response_body()
    del body["usage"]
    mock_post(monkeypatch, body)
    result = runner.run_gnani(model, defaults, "Hello")
    assert result["input_tokens"] is None and result["output_tokens"] is None
    assert result["cost_usd"] is None


@pytest.mark.parametrize("bad", [-1, True, "12", 1.2])
def test_invalid_usage(monkeypatch, setup, bad):
    model, defaults = setup
    body = response_body()
    body["usage"]["completion_tokens"] = bad
    mock_post(monkeypatch, body)
    row = runner.execute(model, defaults, {"prompt_id":"p","text":"Hello"}, "r", 0)
    assert row["error_code"] == "ValueError" and row["output_tokens"] is None


def test_empty_truncated_answer(monkeypatch, setup):
    model, defaults = setup
    body = response_body()
    body["choices"][0]["message"]["content"] = ""
    body["choices"][0]["finish_reason"] = "length"
    mock_post(monkeypatch, body)
    result = runner.execute(model, defaults, {"prompt_id":"p","text":"Hello"}, "r", 0)
    assert result["error_code"] == "EMPTY_RESPONSE"
    assert result["finish_reason"] == "length" and result["output_tokens"] == 178


def test_historical_hash_unchanged():
    model = runner.load_config()["models"][0]
    defaults = runner.load_config()["defaults"]
    prompt = {"text":"Hello"}
    expected = runner.settings_hash({"runner_version":runner.RUNNER_VERSION,"model":model,
                  "defaults":defaults,"text":"Hello","gemini_pause_seconds":runner.GEMINI_PAUSE_SECONDS})
    assert runner.build_hash(model, defaults, prompt) == expected


@pytest.fixture
def fake_run(tmp_path, monkeypatch, setup):
    model, defaults = setup
    model = copy.deepcopy(model)
    model["max_requests"] = 2
    config = {"experiment":{"dataset":"prompts.jsonl","repeats":1},
              "defaults":defaults,"models":[model]}
    dataset = tmp_path / "prompts.jsonl"
    dataset.write_text("".join(json.dumps({"prompt_id":str(i),"text":"Hello"})+"\n"
                              for i in range(3)), encoding="utf-8")
    monkeypatch.setattr(runner,"ROOT",tmp_path)
    monkeypatch.setattr(runner,"OUTPUT_DIR",tmp_path/"outputs")
    monkeypatch.setattr(runner,"load_config",lambda:config)
    monkeypatch.setattr(runner,"validate_dataset",lambda _:None)
    return tmp_path, config


@pytest.mark.parametrize("flags, message", [([], "allow-gnani"), (["--allow-gnani"], "cap exceeded")])
def test_credit_preflight(monkeypatch, fake_run, flags, message):
    calls = mock_post(monkeypatch)
    monkeypatch.setattr(sys,"argv",["run_sweep","--run-id","test",*flags])
    with pytest.raises(SystemExit,match=message):
        runner.main()
    assert not calls


def test_resume_no_additional_requests(monkeypatch, fake_run):
    path, _ = fake_run
    calls = mock_post(monkeypatch)
    monkeypatch.setattr(sys,"argv",["run_sweep","--run-id","test","--allow-gnani","--limit","2"])
    runner.main()
    result = path/"outputs/test.jsonl"
    original = result.read_bytes()
    runner.main()
    assert len(calls) == 2 and result.read_bytes() == original


@pytest.mark.parametrize("status", [401,402,403,429])
def test_stop_after_first_billing_or_auth_failure(monkeypatch, fake_run, status):
    path, _ = fake_run
    calls = mock_post(monkeypatch,status=status)
    monkeypatch.setattr(sys,"argv",["run_sweep","--run-id","test","--allow-gnani","--limit","2"])
    with pytest.raises(SystemExit, match="stopping run"):
        runner.main()
    assert len(calls) == 1
    rows = runner.read_jsonl(path/"outputs/test.jsonl")
    assert len(rows) == 1 and rows[0]["error_code"] == str(status)


def test_dataset_validation_from_regular_terminal(monkeypatch, tmp_path, capsys):
    # Module invocation must resolve src imports without relying on PyCharm.
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.chdir(tmp_path)
    runner.validate_dataset(runner.ROOT / "data/prompts/pilot.jsonl")
    assert "50 records valid" in capsys.readouterr().out
