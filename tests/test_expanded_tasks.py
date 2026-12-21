import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from src.validate_data import PromptRecord


def sample():
    return json.loads(Path('data/prompts/pilot.jsonl').read_text(encoding='utf-8').splitlines()[0])


@pytest.mark.parametrize('task', ['chat', 'factual', 'summarize', 'translate', 'reasoning', 'math', 'coding'])
def test_supported_task(task):
    row = sample()
    row['task'] = task
    assert PromptRecord(**row).task == task


def test_unknown_task_rejected():
    row = sample()
    row['task'] = 'unsupported_task'
    with pytest.raises(ValidationError):
        PromptRecord(**row)
