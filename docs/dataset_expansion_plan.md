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

## Full dataset expansion

The preceding sections describe the original 60-intent release. The next
candidate targets 150 intent groups and 1,500 prompts, keeping the five
pilot intents outside the benchmark. The committed V5 source supplies
INT006–INT065, including its two Romanized Telugu corrections.

Use `configs/dataset_expansion_full.json` and
`data/prompts/intent_allocation_full.json` when authoring the new data.
The full allocation contains the original 60 entries followed by 90
new entries (INT066–INT155). Existing task labels and split assignments
are preserved. The new allocations use seed 42 within each task and
difficulty group, with training and test representation at every
difficulty. The committed allocation is the authority for later runs.

| Task | Existing intents | New intents | Final intents | Final prompts |
|---|---:|---:|---:|---:|
| Chat | 8 | 12 | 20 | 200 |
| Factual | 8 | 12 | 20 | 200 |
| Summarization | 8 | 12 | 20 | 200 |
| Translation | 8 | 12 | 20 | 200 |
| Reasoning | 8 | 12 | 20 | 200 |
| Mathematics | 10 | 15 | 25 | 250 |
| Coding | 10 | 15 | 25 | 250 |
| Total | 60 | 90 | 150 | 1500 |

| Split | Existing intents | New intents | Final intents | Final prompts |
|---|---:|---:|---:|---:|
| Train | 42 | 42 | 84 | 840 |
| Validation | 9 | 9 | 18 | 180 |
| Test | 9 | 39 | 48 | 480 |

Retain all ten language/form variants in each group. Per final language,
the target is 150 English controls and 450 prompts in each Indic language.
The larger test allocation permits more meaningful paired intent-level
comparisons. Test prompts and references must remain outside router
training and model, threshold or judge calibration decisions.

`data/intents/expansion_briefs.json` defines 90 planned topics and
difficulty levels. The five non-math/non-coding tasks have four new
intents per difficulty. Math and coding have five each. Translation
briefs cover each of the 12 ordered source/target language pairs
exactly once among the four supported languages. Keep source text and
target language consistent across the ten instruction variants of
each translation intent.

The briefs are authoring specifications. They are not the added prompt
records, and their answers and language quality have not been reviewed.
Construct the English controls and references, then the nine Indic
variants, in small task batches. Check factual evidence, all numerical
and logical conditions, reference calculations, executable coding
examples, and translation equivalence before merging into a new candidate.
Check topic and task overlap with both the pilot and all existing intents;
the lexical audit alone cannot rule out semantic duplication.

Keep V5 immutable. The combined dataset must regenerate its 600 rows
exactly, add 900 records from the allocated IDs, pass full-matrix validation
and leakage checks, and document the quality review and its limitations.
No benchmark results should be used to move examples between splits.

Run `python -m pytest tests/test_dataset_expansion_plan.py -q` to verify
the allocation, intent brief coverage and integration with the existing
generator. Full candidate validation remains pending until all new prompt
records and references exist.
