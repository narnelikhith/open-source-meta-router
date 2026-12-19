import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import inspect_run as inspector


GOOD = dict(run_id='test_run', prompt_id='INT001_en_english', model_name='mock_model', provider='google', model_version='v1', repeat_index=0, timestamp='2026-12-19T10:00:00+00:00', temperature=0.0, max_output_tokens=1024, settings_hash='a'*64, input_tokens=10, output_tokens=2, cost_usd=None, latency_ms=100, time_to_first_token_ms=None, finish_reason='stop', retry_count=0, error_code=None, raw_output='New Delhi')


def write_record(tmp_path, record):
    path = tmp_path / 'test_run.jsonl'
    path.write_text(json.dumps(record)+chr(10), encoding='utf-8')
    return path


def test_valid_record(tmp_path):
    assert inspector.load_records(write_record(tmp_path, GOOD)) == [GOOD]


@pytest.mark.parametrize('record', [None, [], 42, 'invalid'])
def test_reject_non_object(tmp_path, record):
    with pytest.raises(SystemExit):
        inspector.load_records(write_record(tmp_path, record))


def test_reject_missing_field(tmp_path):
    record = dict(GOOD)
    del record['prompt_id']
    with pytest.raises(SystemExit):
        inspector.load_records(write_record(tmp_path, record))

@pytest.mark.parametrize('field,value', [('input_tokens', -1), ('output_tokens', -1), ('latency_ms', -100), ('cost_usd', -0.01), ('input_tokens', True), ('output_tokens', 2.5), ('latency_ms', '100'), ('repeat_index', -1), ('retry_count', -1), ('model_name', ''), ('run_id', []), ('raw_output', 42), ('max_output_tokens', 0)])
def test_invalid_field_values(tmp_path, field, value):
    record = dict(GOOD)
    record[field] = value
    with pytest.raises(SystemExit):
        inspector.load_records(write_record(tmp_path, record))


@pytest.mark.parametrize('value', [float('nan'), float('inf'), float('-inf')])
def test_nonfinite_cost(tmp_path, value):
    record = dict(GOOD, cost_usd=value)
    with pytest.raises(SystemExit):
        inspector.load_records(write_record(tmp_path, record))


def test_token_totals_include_failed(capsys):
    failed = dict(GOOD, error_code='503', input_tokens=5, output_tokens=3, raw_output=None)
    inspector.summarize([GOOD, failed])
    out = capsys.readouterr().out
    assert 'Total reported input tokens: 15' in out
    assert 'Total reported output tokens: 5' in out


def test_successful_latency_only(capsys):
    failed = dict(GOOD, error_code='503', latency_ms=900, raw_output=None)
    inspector.summarize([GOOD, failed])
    assert 'Average final-attempt latency (successful, ms): 100.00' in capsys.readouterr().out


def test_unknown_cost_reporting(capsys):
    inspector.summarize([GOOD])
    out = capsys.readouterr().out
    assert 'Known cost subtotal (USD): N/A' in out
    assert 'Unknown cost records: 1' in out


def test_failed_truncation_summary(capsys):
    failed = dict(GOOD, error_code='503', finish_reason='length', raw_output=None)
    inspector.summarize([GOOD, failed])
    assert 'Truncated: 0' in capsys.readouterr().out


def test_inspector_locked_run(tmp_path, monkeypatch):
    path = write_record(tmp_path, GOOD)
    monkeypatch.setattr(inspector, 'OUTPUT_DIR', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['inspect_run.py', '--run-id', 'test_run'])
    original = path.read_bytes()
    with inspector.acquire_run_lock(path):
        with pytest.raises(SystemExit, match='Cannot acquire run lock'):
            inspector.main()
    assert path.read_bytes() == original


def test_inspector_read_only(tmp_path, monkeypatch, capsys):
    path = write_record(tmp_path, GOOD)
    original = path.read_bytes()
    monkeypatch.setattr(inspector, 'OUTPUT_DIR', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['inspect_run.py', '--run-id', 'test_run'])
    inspector.main()
    assert 'Inspection completed.' in capsys.readouterr().out
    assert path.read_bytes() == original
    with inspector.acquire_run_lock(path):
        pass


def test_inspector_releases_lock_on_invalid_record(tmp_path, monkeypatch):
    path = write_record(tmp_path, None)
    monkeypatch.setattr(inspector, 'OUTPUT_DIR', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['inspect_run.py', '--run-id', 'test_run'])
    with pytest.raises(SystemExit, match='Invalid result object'):
        inspector.main()
    with inspector.acquire_run_lock(path):
        pass
