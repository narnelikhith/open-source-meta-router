import httpx
import pytest

from src import run_sweep as runner


@pytest.fixture
def model():
    return {
        'name': 'gemma4_e4b',
        'provider': 'lmstudio',
        'model_id': 'google/gemma-4-e4b',
        'base_url': 'http'+chr(58)+'//127.0.0.1:1234',
        'billing_mode': 'local',
        'execution': 'local',
        'enabled': True
    }


@pytest.fixture
def defaults():
    return {
        'temperature': 0.0,
        'max_output_tokens': 1024,
        'timeout_seconds': 180,
        'max_retries': 3
    }


@pytest.fixture
def api_response():
    return {
        'model': 'google/gemma-4-e4b',
        'choices': [{
            'message': {'content': '20', 'reasoning_content': 'Internal reasoning'},
            'finish_reason': 'stop'
        }],
        'usage': {
            'prompt_tokens': 30,
            'completion_tokens': 10,
            'total_tokens': 40,
            'completion_tokens_details': {'reasoning_tokens': 7}
        }
    }


def mock_response(monkeypatch, data):
    def fake_post(url, **kwargs):
        return httpx.Response(200, json=data, request=httpx.Request('POST', url))
    monkeypatch.setattr(runner.httpx, 'post', fake_post)


def test_successful_response(monkeypatch, model, defaults, api_response):
    mock_response(monkeypatch, api_response)
    result = runner.run_lmstudio(model, defaults, '12 + 8')
    assert result['raw_output'] == '20'
    assert result['cost_usd'] == 0.0
    assert result['model_version'] == model['model_id']


def test_token_extraction(monkeypatch, model, defaults, api_response):
    mock_response(monkeypatch, api_response)
    result = runner.run_lmstudio(model, defaults, 'Hello')
    assert result['input_tokens'] == 30
    assert result['output_tokens'] == 10


def test_reasoning_not_double_counted(monkeypatch, model, defaults, api_response):
    mock_response(monkeypatch, api_response)
    result = runner.run_lmstudio(model, defaults, 'Hello')
    assert result['output_tokens'] == 10
    assert result['raw_output'] == '20'
    assert 'reasoning_content' not in result


def test_missing_usage(monkeypatch, model, defaults, api_response):
    api_response.pop('usage')
    mock_response(monkeypatch, api_response)
    result = runner.run_lmstudio(model, defaults, 'Hello')
    assert result['input_tokens'] is None
    assert result['output_tokens'] is None


def test_finish_reason(monkeypatch, model, defaults, api_response):
    api_response['choices'][0]['finish_reason'] = 'max_tokens'
    mock_response(monkeypatch, api_response)
    result = runner.run_lmstudio(model, defaults, 'Hello')
    assert result['finish_reason'] == 'length'


def test_unicode_response(monkeypatch, model, defaults, api_response):
    value = chr(0x0C24)+chr(0x0C46)+chr(0x0C32)+chr(0x0C41)+chr(0x0C17)+chr(0x0C41)
    api_response['choices'][0]['message']['content'] = value
    mock_response(monkeypatch, api_response)
    result = runner.run_lmstudio(model, defaults, 'Hello')
    assert result['raw_output'] == value


def test_request_payload(monkeypatch, model, defaults, api_response):
    def fake_post(url, **kwargs):
        assert url == model['base_url'] + '/v1/chat/completions'
        assert kwargs['timeout'] == 180
        assert kwargs['json'] == {'model': model['model_id'], 'messages': [{'role': 'user', 'content': 'Test prompt'}], 'temperature': 0.0, 'max_tokens': 1024, 'stream': False}
        return httpx.Response(200, json=api_response, request=httpx.Request('POST', url))
    monkeypatch.setattr(runner.httpx, 'post', fake_post)
    runner.run_lmstudio(model, defaults, 'Test prompt')


def test_provider_dispatch(monkeypatch, model, defaults, api_response):
    mock_response(monkeypatch, api_response)
    prompt = {'prompt_id': 'TEST001', 'text': '12 + 8'}
    result = runner.execute(model, defaults, prompt, 'test_run', 0)
    assert result['provider'] == 'lmstudio'
    assert result['raw_output'] == '20'
    assert result['error_code'] is None
    assert result['retry_count'] == 0
    assert result['latency_ms'] >= 0


def test_empty_response(monkeypatch, model, defaults, api_response):
    api_response['choices'][0]['message']['content'] = ''
    mock_response(monkeypatch, api_response)
    prompt = {'prompt_id': 'TEST001', 'text': 'Hello'}
    result = runner.execute(model, defaults, prompt, 'test_run', 0)
    assert result['error_code'] == 'EMPTY_RESPONSE'
    assert result['retry_count'] == 0


@pytest.mark.parametrize('status', [429, 503])
def test_http_retry(monkeypatch, model, defaults, api_response, status):
    calls = []
    delays = []
    def fake_post(url, **kwargs):
        calls.append(url)
        request = httpx.Request('POST', url)
        if len(calls) == 1:
            return httpx.Response(status, request=request)
        return httpx.Response(200, json=api_response, request=request)
    monkeypatch.setattr(runner.httpx, 'post', fake_post)
    monkeypatch.setattr(runner.time, 'sleep', delays.append)
    result = runner.execute(model, defaults, {'prompt_id': 'TEST001', 'text': 'Hello'}, 'test_run', 0)
    assert len(calls) == 2
    assert result['retry_count'] == 1
    assert result['error_code'] is None
    assert result['raw_output'] == '20'
    assert delays == [15 if status == 429 else 1]


def test_http_400(monkeypatch, model, defaults):
    calls = []
    def fake_post(url, **kwargs):
        calls.append(url)
        return httpx.Response(400, request=httpx.Request('POST', url))
    monkeypatch.setattr(runner.httpx, 'post', fake_post)
    result = runner.execute(model, defaults, {'prompt_id': 'TEST001', 'text': 'Hello'}, 'test_run', 0)
    assert result['error_code'] == '400'
    assert result['retry_count'] == 0
    assert len(calls) == 1


@pytest.mark.parametrize('error_type', [httpx.ConnectError, httpx.ReadTimeout])
def test_transport_failure(monkeypatch, model, defaults, error_type):
    calls = []
    def fake_post(url, **kwargs):
        calls.append(url)
        raise error_type('Simulated failure', request=httpx.Request('POST', url))
    monkeypatch.setattr(runner.httpx, 'post', fake_post)
    monkeypatch.setattr(runner.time, 'sleep', lambda seconds: None)
    result = runner.execute(model, defaults, {'prompt_id': 'TEST001', 'text': 'Hello'}, 'test_run', 0)
    assert result['error_code'] == error_type.__name__
    assert result['retry_count'] == 3
    assert len(calls) == 4
    assert result['raw_output'] is None


def test_malformed_response(monkeypatch, model, defaults):
    mock_response(monkeypatch, {'choices': []})
    result = runner.execute(model, defaults, {'prompt_id': 'TEST001', 'text': 'Hello'}, 'test_run', 0)
    assert result['error_code'] == 'IndexError'
    assert result['retry_count'] == 0
    assert result['raw_output'] is None
