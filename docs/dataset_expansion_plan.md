# Expanded Multilingual Dataset Plan

## Scope

Create 600 new prompts from 60 underlying intents. Preserve the original 50-prompt pilot unchanged. New intent IDs range from INT006 to INT065.

## Task Distribution

| Task | Intents | Prompts |
|---|---:|---:|
| Chat | 8 | 80 |
| Factual | 8 | 80 |
| Summarization | 8 | 80 |
| Translation | 8 | 80 |
| Reasoning | 8 | 80 |
| Mathematics | 10 | 100 |
| Coding | 10 | 100 |
| Total | 60 | 600 |

## Dataset Splits

Training: 42 intents and 420 prompts.
Validation: 9 intents and 90 prompts.
Testing: 9 intents and 90 prompts.

All ten renderings of an intent must belong to the same split. Use deterministic task-aware split assignment with seed 42. Keep the original pilot outside the expanded dataset.

## Quality Requirements

- Preserve meaning across all language variants.
- Use equivalent translation targets within each intent.
- Provide accurate references for mathematical and coding tasks.
- Mark machine-generated records as unreviewed until genuinely reviewed.
- Reject duplicate prompt IDs and duplicate texts.
- Require all ten language-form combinations per intent.
- Review semantic duplication across dataset splits.
- Preserve UTF-8 encoding and original experimental records.

## Limitations

Structural validation does not establish linguistic correctness. Mathematical verification and safe code execution require separate implementation. The expanded dataset must be reviewed before final research claims are made.
