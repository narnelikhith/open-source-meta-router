import json
import pytest
from unittest.mock import MagicMock
from src.judge_responses import evaluate_response, POINT_LIMITS, append_jsonl, load_jsonl

@pytest.mark.parametrize('mode', ['valid', 'invalid_json', 'empty', 'invalid_score', 'api_failure'])
def test_mock_api(mode):
    client = MagicMock()
    output = {**POINT_LIMITS, 'rationale': 'Test'}
    if mode == 'invalid_score':
        output['correctness'] = 100
    client.models.generate_content.return_value.text = json.dumps(output)
    if mode == 'invalid_json':
        client.models.generate_content.return_value.text = 'Invalid JSON'
    if mode == 'empty':
        client.models.generate_content.return_value.text = ''
    if mode == 'api_failure':
        client.models.generate_content.side_effect = RuntimeError('Mock failure')
    config = {'model_id': 'test-model', 'temperature': 0.0, 'max_output_tokens': 2048}
    prompt = {'text': '2+2?', 'task': 'factual', 'language': 'en', 'form': 'english', 'reference': '4', 'reference_type': 'exact'}
    result = {'raw_output': '4'}
    if mode == 'valid':
        assert evaluate_response(client, config, 'Rubric', prompt, result)['score'] == 1.0
    else:
        with pytest.raises(RuntimeError if mode == 'api_failure' else ValueError):
            evaluate_response(client, config, 'Rubric', prompt, result)

def test_jsonl_append(tmp_path):
    p = tmp_path / 'scores.jsonl'
    append_jsonl(p, {'score': 0.8})
    append_jsonl(p, {'score': 0.9})
    assert load_jsonl(p) == [{'score': 0.8}, {'score': 0.9}]

def test_invalid_jsonl(tmp_path):
    p = tmp_path / 'invalid.jsonl'
    p.write_text('Invalid JSON', encoding='utf-8')
    with pytest.raises(ValueError):
        load_jsonl(p)

def test_unicode_jsonl(tmp_path):
    p = tmp_path / 'unicode.jsonl'
    r = {'rationale': chr(3108)+chr(2990)+chr(2361)}
    append_jsonl(p, r)
    assert load_jsonl(p) == [r]
