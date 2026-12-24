# DS05 - Expanded Dataset Generation Results

## Dataset summary

- Dataset: multilingual_expanded_v1.jsonl
- Total prompts: 600
- Independent intents: 60
- Languages: English 60, Telugu 180, Tamil 180, Hindi 180
- Forms: English 60, native 180, romanized 180, code-mixed 180
- Tasks: chat 80, factual 80, summarization 80, translation 80, reasoning 80, mathematics 100, coding 100
- Difficulty: easy 210, medium 230, hard 160
- Prompt splits: train 420, validation 90, test 90
- Intent splits: train 42, validation 9, test 9

## Verification results

- Full-matrix validation: 600 records passed
- Batch-to-combined record equivalence: PASS
- Manifest integrity: PASS
- Intent-level split isolation: PASS
- Cross-split pairs examined: 83700
- Audit similarity threshold: 0.90
- Intent overlap: 0
- Exact duplicates: 0
- Normalized duplicates: 0
- Near duplicates: 0
- Coding reference regression tests: 50 passed
- Full project regression tests: 563 passed in 13.37 seconds
- Git formatting check: PASS
- Dataset commit: 0c8661c
- Coding commit: 7b3f337
- SHA256: 37c85738b72e05b61b8061adbea4c2234b0c5787e38d5ca29d56b7ed159875cc

## Provenance and limitations

All 600 records use Schema V2, machine provenance and unreviewed status. Batch manifests preserve recorded generation metadata. Combined generator identity and date are unspecified because batch metadata is incomplete. Exact backend model version is unverified.
The lexical audit does not establish absence of semantic leakage. Structural validation does not establish linguistic correctness. Coding reference tests do not evaluate generated model responses or algorithmic complexity.
Native-language review, semantic equivalence checks, independent evaluation and full benchmarking remain pending.
The dataset is structurally validated but not yet accepted for final research benchmarking.

## Next phase

DS06 - Native-language review, reference verification and semantic quality assessment.
