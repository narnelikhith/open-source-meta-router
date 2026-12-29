# DS06 wording correction checkpoint

## Changes

The candidate incorporates the 100 proposed wording corrections into a separate version of the DS05 source intents and dataset. The scholarship item INT043 now explicitly says Asha and Ravi submitted before the deadline in all ten forms. The remaining 90 changes specify Python 3 in the non-English variants of the ten coding intents.

The correction log records 33 Telugu wording approvals, 66 Tamil and Hindi approvals in principle by the project owner, and one English wording correction checked by the assistant. All 600 records retain machine provenance and unreviewed status. Complete semantic and linguistic review, independent review of references, and formal benchmark acceptance remain pending.

The original 600 records in multilingual_expanded_v1.jsonl and its source files remain intact. Every candidate prompt ID, intent ID, split, schema field and reference matches V1 except for the 100 text edits. Earlier response logs belong to their original dataset version.

## Verification

- 600 prompts across 60 independent intents
- 420 training, 90 validation and 90 test prompts
- Full-matrix structural validation passed
- 83,700 cross-split pairs checked at the existing 0.90 lexical threshold
- Zero intent overlaps, exact duplicates, normalized duplicates or near duplicates
- Full existing snapshot regression suite including the earlier offline extension passed, 574 tests
- V1 SHA-256: 37c85738b72e05b61b8061adbea4c2234b0c5787e38d5ca29d56b7ed159875cc
- V2 candidate SHA-256: 229b2a32f60f06174b4a85c73ced382967b8828cf645497d14cb440980ec59e2

Lexical checks establish neither the absence of semantic overlap nor the quality of language variants. Review decisions and the audit output are stored in data/reviews/.

## Verify in PyCharm

Run from the project root with its existing Python environment activated.

```text
python -m src.validate_data data/prompts/multilingual_expanded_v2_candidate.jsonl --full-matrix
python -m src.audit_dataset --dataset data/prompts/multilingual_expanded_v2_candidate.jsonl
python -m pytest -q
```

The candidate can be reproduced using the versioned source intents, the existing allocation and the new configuration. Choose a new output filename or a temporary directory to avoid replacing the published candidate.

```text
python -m src.expand_dataset --intents data/intents/all_intents_v2_candidate.json --allocation data/prompts/intent_allocation.json --config configs/dataset_expansion_v2_candidate.json --output data/prompts/multilingual_expanded_v2_candidate_rebuild.jsonl --require-complete --generation-prompt-version ds06-wording-corrections-v1
```

The generated dataset bytes should match the candidate SHA-256. The manifest creation timestamp will differ.

The next dataset-quality task is reviewing the full intent groups and recording decisions with prompt-specific evidence. A separate final benchmark version can be published when those checks are complete.
