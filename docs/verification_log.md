# Project Verification Log

This document records dated verification results, outstanding warnings, and experimental limitations.

## Checkpoint: 2026-12-20

### 1\. Environment and Software Verification

|Check|Result|
|-|-|
|Operating system|Windows|
|Development environment|PyCharm and CMD|
|Python|3.12.16|
|Dependency compatibility|37 packages compatible|
|Automated regression tests|82 passed, 0 failed|
|Latest standalone test duration|2.77 seconds|
|Dataset validation|50 valid records|
|Full language-form matrix|Passed|
|Project audit|74 PASS, 4 WARN, 0 FAIL|
|Cross-document checks|10/10 passed|
|Git whitespace checks|Passed at audit checkpoint|
|Basic credential scan|21 files checked; passed|

### 2\. Dataset Verification

* Total prompts: 50.
* Underlying intents: 5.
* Telugu: 15; Tamil: 15; Hindi: 15; English: 5.
* Native: 15; Romanized: 15; code-mixed: 15; English control: 5.
* Easy: 30; medium: 20; hard: 0.
* Train: 20; validation: 10; test: 20.
* Machine-generated prompts: 50.
* Unreviewed prompts: 50.
* Structural validation passed; linguistic correctness remains unverified.

### 3\. Model Verification

* Enabled models: 2.
* Cloud model: gemini\_flash\_lite.
* Local model: qwen3\_8b.
* Ollama model availability confirmed: qwen3:8b, 5.2 GB.
* Gemini API key presence confirmed; authentication was not tested by the audit.

### 4\. Recovery Experiment

|Metric|Result|
|-|-|
|Run ID|recovery\_001|
|Recorded requests|4|
|Failed requests|0|
|Technical success rate|100%|
|Truncated responses|1|
|Truncation rate|25%|
|Unknown costs|2|
|Unknown cost proportion|50%|

These results represent a small technical smoke test, not a formal model-quality benchmark. Technical success does not establish answer correctness.

### 5\. Outstanding Warnings Register

|ID|Warning|Required action|Status|
|-|-|-|-|
|W01|Native review labels|Review 45 non-English prompts|Open|
|W02|Result limitations|Track truncation and unknown costs during benchmarking|Open|
|W03|Manual documentation consistency|Review documentation changes and final corrections|Review in progress|
|W04|Clean working tree|Controlled staging and commit|Open|

Warnings are not equivalent to failed automated tests. They identify limitations and outstanding work.

### 6\. Verification Limitations

* Live failed-request recovery remains unverified.
* Independent reproduction of the pinned environment remains pending.
* Current provider authentication and available quotas are not established by the audit.
* Native-speaker review remains pending.
* Unknown API costs must not be treated as zero.
* Recorded latency excludes earlier attempts and retry delays.
* Automated tests do not establish research novelty or model quality.
* Audit counts do not represent project completion percentage.
* The basic credential scan is not a comprehensive security audit.

### 7\. Next Actions

* Complete final documentation review.
* Review environment template and stage approved files.
* Commit and push verified changes.
* Execute the full 50-prompt, two-model pilot experiment.
* Inspect pilot results and preserve raw outputs.
* Integrate and evaluate the offline router prototype.
* Perform preliminary token-cost analysis.

### 8\. Git Checkpoint

* Local commit at verification: 804edff.
* Remote-tracking commit at verification: b82c197.
* Documentation changes were uncommitted at the time of verification.

## Pilot Experiment and Offline Router Checkpoint - December 20, 2026

* Pilot dataset: 50 prompts across five intents.
* Experimental requests: 100; successful: 100; failed: 0; truncated: 8.
* Offline router prototype and replay completed.
* Preliminary token analysis completed; six corrected V3 reports.
* V2 and V3 reports verified byte-identical.
* Research documentation corrections: 6/6 verified.
* Automated tests: 194 passed.
* Project audit: 79 PASS, 5 WARN, 0 FAIL.
* Basic credential scan: 28 files passed.
* Native-speaker review and response quality evaluation remain pending.
* Raw experimental logs retained locally.
* ## 2026-12-21 — Three-model integration and configuration hardening

### Benchmark verification

* Integrated Gemma 3 4B as the third candidate model.
* Completed 50 Gemma benchmark requests.
* Technical successes: 50/50.
* Truncated responses: 1/50.
* Average latency: 10017.12 ms.
* Total input tokens: 2546.
* Total output tokens: 8217.
* Average automated quality score: 0.7562.
* Average language fidelity: 0.8010.
* Evaluation coverage: 50/50.

### Combined pilot verification

* Dataset prompts: 50.
* Candidate models: 3.
* Benchmark responses: 150.
* Automated quality scores: 150.
* Missing scores: 0.
* Duplicate scores: 0.
* Benchmark integrity: PASS.

### Configuration hardening

* Added custom configuration selection through --config.
* Added a dedicated Gemma pilot configuration.
* Added structural YAML validation.
* Verified backward compatibility.
* Verified explicit CLI configuration selection.
* Configuration tests: 21 passed.
* Full regression suite: 268 passed.
* Git whitespace validation: PASS.

### Evaluation recovery

* Recovered one judge-side ServerError.
* Preserved all 49 previously saved Gemma scores.
* Successfully evaluated the missing response.

### Remaining limitations

* Human evaluation remains pending.
* Potential automated judge self-evaluation bias.
* Only five underlying prompt intents.
* Comprehensive configuration parameter validation pending.
* Automated CLI integration testing pending.
* Dedicated mathematical and coding verification pending.
* Benchmark outputs and scores retained locally.

## T31 - Three-model comparative analysis

* Matched 150 responses and 150 evaluations across three models.
* Completed language, form, task and script analysis.
* Completed tradeoff, oracle, rule-routing and failure analysis.
* Exported 12 CSV reports containing 276 data rows.
* Verified all 12 reproduced reports using SHA-256 hashes: PASS.
* Comparison tests: 77 passed.
* Full regression suite: 345 passed.
* Git whitespace validation: PASS.
* Raw responses, scores and generated reports retained locally.
* Human validation and held-out routing evaluation remain pending.

## LM08 - Four-model comparative analysis

* Integrated Gemma 4 E4B through LM Studio.
* Matched 200 benchmark responses and 200 automated quality scores.
* Technical successes: 200/200; truncated responses: 10/200.
* Gemma 4 quality: 97.60 percent; language fidelity: 98.10 percent.
* Generalized comparison and export model groups.
* Exported 12 four-model reports containing 360 data rows.
* Four-model SHA-256 reproducibility: 12/12 PASS.
* Three-model backward compatibility: 12/12 PASS.
* Comparison tests: 87 passed.
* Full regression suite: 370 passed.
* Git whitespace validation: PASS.
* Independent human evaluation and held-out ML routing remain pending.
* Raw responses, scores and generated reports retained locally.



## DS02 - Dataset expansion infrastructure

* Expanded schema supports seven task categories.
* Allocated 60 new intents and 600 planned prompts.
* Intent-level split: 42 train, 9 val, 9 test.
* Expansion-specific tests: 41 passed in 0.39s.
* Full regression suite: 419 passed in 5.42s.
* Validated JSONL writing, overwrite protection and temporary-file cleanup passed.
* Pilot dataset remains separate.
* Actual dataset generation, semantic review, translation source consistency, generator provenance and leakage auditing remain pending.
*
*
*
* \## DS04 - Dataset Infrastructure Hardening
*
* Date: 2026-12-23
*
* Implemented:
*
* \- Schema V2 with explicit translation metadata.
* \- Frozen legacy pilot record compatibility.
* \- Reserved original pilot intent identifiers.
* \- Shared Unicode normalization.
* \- Improved Latin-script validation.
* \- Dataset provenance manifests with SHA-256 fingerprints.
* \- Safe dataset and manifest publication.
* \- Cross-split lexical leakage auditing.
* \- Version-aware judge evaluation payloads.
* \- Evaluation protocol V2 instructions and configuration.
* \- CLI evaluation preflight safeguards.
* \- Automated regression and integration tests.
*
* Preserved:
*
* \- Original 50-prompt pilot dataset.
* \- Historical model responses and evaluation scores.
* \- Original V1 judge configuration and instructions.
*
* Pilot lexical audit:
*
* \- 50 prompts.
* \- 5 independent intents.
* \- 800 cross-split, different-intent pairs.
* \- Zero detected intent overlap.
* \- Zero detected exact duplicates.
* \- Zero detected normalized duplicates.
* \- Zero detected lexical near duplicates.
*
* Limitations:
*
* \- Lexical auditing does not establish absence of semantic leakage.
* \- Generated dataset content requires human review.
* \- Judge reliability requires independent evaluation.
* \- Passing software tests does not establish ML router accuracy.
* \- The expanded dataset and trained router are not yet completed.
*

Final automated verification:

- V2 judge tests: 30 passed.
- Complete regression suite: 563 passed.

## DS05 - Expanded Dataset Generation

- Dataset: multilingual_expanded_v1.jsonl
- Structural validation: 600 records passed
- Independent intents: 60
- Cross-split lexical audit: 83700 pairs, zero findings
- Coding reference tests: 50 passed
- Project regression tests: 563 passed in 13.37 seconds
- Dataset commit: 0c8661c
- Manifest integrity and batch equivalence: PASS
- Status: structurally validated; linguistic and semantic review pending DS06
- Detailed report: docs/dataset_generation_results.md
