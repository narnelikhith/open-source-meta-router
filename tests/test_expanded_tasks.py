import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from src.validate_data import PromptRecord


def sample():
    row = json.loads(Path('data/prompts/pilot.jsonl').read_text(encoding='utf-8').splitlines()[0])
    row.update(schema_version=2, intent_id='INT903', prompt_id='INT903_en_english')
    return row


@pytest.mark.parametrize('task', ['chat', 'factual', 'summarize', 'translate', 'reasoning', 'math', 'coding'])
def test_supported_task(task):
    row = sample()
    row['task'] = task
    if task == 'translate':
        row.update(instruction='Translate into Hindi:', source_text='Knowledge is power.', source_language='en', target_language='hi', reference='\u091c\u094d\u091e\u093e\u0928 \u0939\u0940 \u0936\u0915\u094d\u0924\u093f \u0939\u0948\u0964', reference_type='translation')
        row['text'] = row['instruction'] + '\n\n' + row['source_text']
    assert PromptRecord(**row).task == task


def test_unknown_task_rejected():
    row = sample()
    row['task'] = 'unsupported_task'
    with pytest.raises(ValidationError):
        PromptRecord(**row)
