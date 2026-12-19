import json
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "src")
)

import run_sweep as runner


MODEL = {
    "name": "mock_gemini",
    "provider": "google",
    "model_id": "mock-model"
}

DEFAULTS = {
    "temperature": 0,
    "max_output_tokens": 1024,
    "timeout_seconds": 180,
    "max_retries": 2
}

PROMPT = {
    "prompt_id": "INT001_en_english",
    "text": "What is the capital of India?"
}

RESULT = {
    "raw_output": "New Delhi",
    "input_tokens": 10,
    "output_tokens": 2,
    "model_version": "mock-v1",
    "finish_reason": "stop",
    "cost_usd": None
}


def test_successful_response(monkeypatch):
    monkeypatch.setattr(
        runner, "run_gemini",
        lambda *args: dict(RESULT)
    )

    record = runner.execute(
        MODEL, DEFAULTS, PROMPT, "test_run", 0
    )

    assert record["raw_output"] == "New Delhi"
    assert record["error_code"] is None
    assert record["retry_count"] == 0
    assert record["input_tokens"] == 10
    assert record["output_tokens"] == 2
    assert record["finish_reason"] == "stop"
    assert record["latency_ms"] >= 0


@pytest.mark.parametrize('raw', [None, '', '   '])
def test_empty_response(monkeypatch, raw):
    monkeypatch.setattr(runner, 'run_gemini', lambda *args: dict(RESULT, raw_output=raw))
    record = runner.execute(MODEL, DEFAULTS, PROMPT, 'test_run', 0)
    assert record['error_code'] == 'EMPTY_RESPONSE'
    assert record['retry_count'] == 0


def test_retryable_error(monkeypatch):
    calls = []
    delays = []
    class RateLimitError(Exception):
        status_code = 429
    def fake_provider(*args):
        calls.append(1)
        if len(calls) == 1:
            raise RateLimitError()
        return dict(RESULT)
    monkeypatch.setattr(runner, 'run_gemini', fake_provider)
    monkeypatch.setattr(runner.time, 'sleep', delays.append)
    record = runner.execute(MODEL, DEFAULTS, PROMPT, 'test_run', 0)
    assert len(calls) == 2
    assert delays == [15]
    assert record['retry_count'] == 1
    assert record['error_code'] is None
    assert record['raw_output'] == 'New Delhi'


def test_non_retryable_error(monkeypatch):
    calls = []
    delays = []
    class AuthenticationError(Exception):
        status_code = 401
    def fake_provider(*args):
        calls.append(1)
        raise AuthenticationError()
    monkeypatch.setattr(runner, 'run_gemini', fake_provider)
    monkeypatch.setattr(runner.time, 'sleep', delays.append)
    record = runner.execute(MODEL, DEFAULTS, PROMPT, 'test_run', 0)
    assert len(calls) == 1
    assert delays == []
    assert record['retry_count'] == 0
    assert record['error_code'] == '401'
    assert record['raw_output'] is None


def test_retry_exhaustion(monkeypatch):
    calls = []
    delays = []
    class ServiceUnavailable(Exception):
        status_code = 503
    def fake_provider(*args):
        calls.append(1)
        raise ServiceUnavailable()
    monkeypatch.setattr(runner, 'run_gemini', fake_provider)
    monkeypatch.setattr(runner.time, 'sleep', delays.append)
    record = runner.execute(MODEL, DEFAULTS, PROMPT, 'test_run', 0)
    assert len(calls) == 3
    assert delays == [1, 2]
    assert record['retry_count'] == 2
    assert record['error_code'] == '503'
    assert record['raw_output'] is None


RUN_RECORD = dict(run_id='test_run', prompt_id=PROMPT['prompt_id'], model_name=MODEL['name'], repeat_index=0)


def test_load_run_valid(tmp_path):
    path = tmp_path / 'run.jsonl'
    path.write_text(json.dumps(RUN_RECORD)+chr(10), encoding='utf-8')
    assert runner.load_run(path, 'test_run') == {runner.record_key(RUN_RECORD): RUN_RECORD}


def test_load_run_duplicate(tmp_path):
    path = tmp_path / 'run.jsonl'
    path.write_text((json.dumps(RUN_RECORD)+chr(10))*2, encoding='utf-8')
    with pytest.raises(SystemExit, match='Duplicate result records'):
        runner.load_run(path, 'test_run')


def test_load_run_id_mismatch(tmp_path):
    path = tmp_path / 'run.jsonl'
    path.write_text(json.dumps(RUN_RECORD)+chr(10), encoding='utf-8')
    with pytest.raises(SystemExit, match='Run ID mismatch'):
        runner.load_run(path, 'other_run')


@pytest.fixture
def mock_experiment(tmp_path, monkeypatch):
    prompts = [PROMPT, dict(PROMPT, prompt_id='INT002_en_english', text='Name the largest planet.')]
    model = dict(MODEL, enabled=True, api_key_env='MOCK_TEST_API_KEY')
    config = dict(experiment=dict(dataset='prompts.jsonl', repeats=1), defaults=dict(DEFAULTS), models=[model])
    dataset = tmp_path / 'prompts.jsonl'
    dataset.write_text(chr(10).join(json.dumps(x) for x in prompts)+chr(10), encoding='utf-8')
    output = tmp_path / 'outputs'
    calls = []
    def fake_provider(model, defaults, text):
        calls.append(text)
        return dict(RESULT)
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'OUTPUT_DIR', output)
    monkeypatch.setattr(runner, 'load_config', lambda: config)
    monkeypatch.setattr(runner, 'validate_dataset', lambda path: None)
    monkeypatch.setattr(runner, 'run_gemini', fake_provider)
    monkeypatch.setattr(runner.time, 'sleep', lambda seconds: None)
    monkeypatch.setenv('MOCK_TEST_API_KEY', 'fake-key')
    return output, calls, config


def test_main_new_run(mock_experiment, monkeypatch):
    output, calls, config = mock_experiment
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'test_run'])
    runner.main()
    path = output / 'test_run.jsonl'
    records = runner.load_run(path, 'test_run')
    assert len(calls) == 2
    assert len(records) == 2
    assert all(r['error_code'] is None for r in records.values())


def test_main_resume(mock_experiment, monkeypatch):
    output, calls, config = mock_experiment
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'test_run'])
    runner.main()
    path = output / 'test_run.jsonl'
    original = path.read_bytes()
    assert len(calls) == 2
    calls.clear()
    runner.main()
    assert calls == []
    assert path.read_bytes() == original
    assert len(runner.load_run(path, 'test_run')) == 2


def test_main_recovery(mock_experiment, monkeypatch):
    output, calls, config = mock_experiment
    provider = runner.run_gemini
    class PermanentError(Exception):
        status_code = 400
    def failing_provider(model, defaults, text):
        if text == PROMPT['text']:
            raise PermanentError()
        return provider(model, defaults, text)
    monkeypatch.setattr(runner, 'run_gemini', failing_provider)
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'original_run'])
    runner.main()
    source = output / 'original_run.jsonl'
    original = source.read_bytes()
    records = runner.load_run(source, 'original_run')
    assert len(records) == 2
    assert sum(r['error_code'] is not None for r in records.values()) == 1
    monkeypatch.setattr(runner, 'run_gemini', provider)
    calls.clear()
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'recovery_run', '--retry-failed-from', 'original_run'])
    runner.main()
    assert calls == [PROMPT['text']]
    recovered = output / 'recovery_run.jsonl'
    results = runner.load_run(recovered, 'recovery_run')
    assert len(results) == 1
    assert all(r['error_code'] is None for r in results.values())
    assert source.read_bytes() == original
    saved = recovered.read_bytes()
    calls.clear()
    runner.main()
    assert calls == []
    assert recovered.read_bytes() == saved
    assert source.read_bytes() == original


def test_resume_changed_settings(mock_experiment, monkeypatch):
    output, calls, config = mock_experiment
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'test_run'])
    runner.main()
    path = output / 'test_run.jsonl'
    original = path.read_bytes()
    calls.clear()
    config['defaults']['temperature'] = 0.5
    with pytest.raises(SystemExit, match='Settings changed'):
        runner.main()
    assert calls == []
    assert path.read_bytes() == original


def test_recovery_changed_settings(mock_experiment, monkeypatch):
    output, calls, config = mock_experiment
    provider = runner.run_gemini
    monkeypatch.setattr(runner, 'run_gemini', lambda *args: dict(RESULT, raw_output=None))
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'original_run'])
    runner.main()
    source = output / 'original_run.jsonl'
    original = source.read_bytes()
    monkeypatch.setattr(runner, 'run_gemini', provider)
    calls.clear()
    config['defaults']['temperature'] = 0.5
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'recovery_run', '--retry-failed-from', 'original_run'])
    with pytest.raises(SystemExit, match='Recovery settings differ'):
        runner.main()
    assert calls == []
    assert source.read_bytes() == original
    assert not (output / 'recovery_run.jsonl').exists()


def test_load_run_interrupted_tail(tmp_path):
    path = tmp_path / 'interrupted.jsonl'
    valid = (json.dumps(RUN_RECORD)+chr(10)).encode('utf-8')
    damaged = bytes([123,34,114,117,110,95,105,100,34,58])
    path.write_bytes(valid+damaged)
    records = runner.load_run(path, 'test_run')
    assert records == {runner.record_key(RUN_RECORD): RUN_RECORD}


def test_repair_preserves_backup(tmp_path):
    path = tmp_path / 'run.jsonl'
    valid = (json.dumps(RUN_RECORD)+chr(10)).encode('utf-8')
    damaged = bytes([123,34,120,34,58])
    path.write_bytes(valid+damaged)
    runner.load_run(path, 'test_run')
    assert path.read_bytes() == valid
    backup = tmp_path / 'run.jsonl.damaged.1'
    assert backup.read_bytes() == damaged
    runner.load_run(path, 'test_run')
    assert len(list(tmp_path.glob('*.damaged.*'))) == 1


def test_reject_internal_corruption(tmp_path):
    path = tmp_path / 'run.jsonl'
    valid = (json.dumps(RUN_RECORD)+chr(10)).encode('utf-8')
    original = valid+bytes([123,10])+valid
    path.write_bytes(original)
    with pytest.raises(SystemExit, match='Corrupted result record'):
        runner.load_run(path, 'test_run')
    assert path.read_bytes() == original
    assert not list(tmp_path.glob('*.damaged.*'))


def test_reject_damaged_source(tmp_path):
    path = tmp_path / 'run.jsonl'
    original = (json.dumps(RUN_RECORD)+chr(10)).encode('utf-8')+bytes([123])
    path.write_bytes(original)
    with pytest.raises(SystemExit, match='Source run contains an incomplete record'):
        runner.load_run(path, 'test_run', repair=False)
    assert path.read_bytes() == original
    assert not list(tmp_path.glob('*.damaged.*'))


def test_interrupted_utf8(tmp_path):
    path = tmp_path / 'run.jsonl'
    valid = (json.dumps(RUN_RECORD)+chr(10)).encode('utf-8')
    damaged = bytes([123,34,120,34,58,34,224,176])
    path.write_bytes(valid+damaged)
    records = runner.load_run(path, 'test_run')
    assert len(records) == 1
    assert path.read_bytes() == valid
    assert (tmp_path / 'run.jsonl.damaged.1').read_bytes() == damaged


def test_restore_missing_newline(tmp_path):
    path = tmp_path / 'run.jsonl'
    valid = json.dumps(RUN_RECORD).encode('utf-8')
    path.write_bytes(valid)
    records = runner.load_run(path, 'test_run')
    assert len(records) == 1
    assert path.read_bytes() == valid+bytes([10])
    assert not list(tmp_path.glob('*.damaged.*'))


def test_reject_corrupted_complete_line(tmp_path):
    path = tmp_path / 'run.jsonl'
    original = (json.dumps(RUN_RECORD)+chr(10)).encode('utf-8')+bytes([123,10])
    path.write_bytes(original)
    with pytest.raises(SystemExit, match='Corrupted result record'):
        runner.load_run(path, 'test_run')
    assert path.read_bytes() == original
    assert not list(tmp_path.glob('*.damaged.*'))


def test_preserve_existing_backup(tmp_path):
    path = tmp_path / 'run.jsonl'
    valid = (json.dumps(RUN_RECORD)+chr(10)).encode('utf-8')
    first = tmp_path / 'run.jsonl.damaged.1'
    first.write_bytes(bytes([123]))
    damaged = bytes([123,34])
    path.write_bytes(valid+damaged)
    runner.load_run(path, 'test_run')
    assert first.read_bytes() == bytes([123])
    assert (tmp_path / 'run.jsonl.damaged.2').read_bytes() == damaged
    assert path.read_bytes() == valid


def test_run_lock_contention(tmp_path):
    path = tmp_path / 'run.jsonl'
    with runner.acquire_run_lock(path):
        with pytest.raises(SystemExit, match='Cannot acquire run lock'):
            runner.acquire_run_lock(path)


def test_independent_run_locks(tmp_path):
    first = tmp_path / 'first.jsonl'
    second = tmp_path / 'second.jsonl'
    with runner.acquire_run_lock(first):
        with runner.acquire_run_lock(second):
            assert True


def test_run_lock_release(tmp_path):
    path = tmp_path / 'run.jsonl'
    with runner.acquire_run_lock(path):
        pass
    with runner.acquire_run_lock(path):
        pass
    assert (tmp_path / 'run.jsonl.lock').exists()


def test_cross_process_lock(tmp_path):
    import subprocess
    path = tmp_path / 'run.jsonl'
    code = 'import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import run_sweep as r; lock = r.acquire_run_lock(Path(sys.argv[2])); lock.close()'
    command = [sys.executable, '-c', code, str(Path(runner.__file__).parent), str(path)]
    with runner.acquire_run_lock(path):
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        assert result.returncode != 0
        assert 'Cannot acquire run lock' in result.stderr
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_lock_release_after_exception(tmp_path):
    path = tmp_path / 'run.jsonl'
    with pytest.raises(RuntimeError):
        with runner.acquire_run_lock(path):
            raise RuntimeError('Simulated failure')
    with runner.acquire_run_lock(path):
        pass


def test_lock_release_after_abrupt_exit(tmp_path):
    import subprocess
    path = tmp_path / 'run.jsonl'
    code = 'import os, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import run_sweep as r; lock = r.acquire_run_lock(Path(sys.argv[2])); os._exit(17)'
    result = subprocess.run([sys.executable, '-c', code, str(Path(runner.__file__).parent), str(path)], capture_output=True, text=True, timeout=30)
    assert result.returncode == 17, result.stderr
    with runner.acquire_run_lock(path):
        pass


def test_main_locked_destination(mock_experiment, monkeypatch):
    output, calls, config = mock_experiment
    output.mkdir(exist_ok=True)
    path = output / 'locked_run.jsonl'
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'locked_run'])
    with runner.acquire_run_lock(path):
        with pytest.raises(SystemExit, match='Cannot acquire run lock'):
            runner.main()
    assert calls == []
    assert not path.exists()


def test_main_locked_recovery_source(mock_experiment, monkeypatch):
    output, calls, config = mock_experiment
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'source_run'])
    runner.main()
    calls.clear()
    source = output / 'source_run.jsonl'
    destination = output / 'retry_run.jsonl'
    original = source.read_bytes()
    monkeypatch.setattr(sys, 'argv', ['run_sweep.py', '--run-id', 'retry_run', '--retry-failed-from', 'source_run'])
    with runner.acquire_run_lock(source):
        with pytest.raises(SystemExit, match='Cannot acquire run lock'):
            runner.main()
    assert calls == []
    assert source.read_bytes() == original
    assert not destination.exists()
    with runner.acquire_run_lock(destination):
        pass
