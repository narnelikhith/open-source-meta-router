# Project Verification Log

This document records dated verification results, outstanding warnings, and experimental limitations.

## Checkpoint: 2026-12-20

### 1. Environment and Software Verification

| Check | Result |
|---|---|
| Operating system | Windows |
| Development environment | PyCharm and CMD |
| Python | 3.12.16 |
| Dependency compatibility | 37 packages compatible |
| Automated regression tests | 82 passed, 0 failed |
| Latest standalone test duration | 2.77 seconds |
| Dataset validation | 50 valid records |
| Full language-form matrix | Passed |
| Project audit | 74 PASS, 4 WARN, 0 FAIL |
| Cross-document checks | 10/10 passed |
| Git whitespace checks | Passed at audit checkpoint |
| Basic credential scan | 21 files checked; passed |

### 2. Dataset Verification

- Total prompts: 50.
- Underlying intents: 5.
- Telugu: 15; Tamil: 15; Hindi: 15; English: 5.
- Native: 15; Romanized: 15; code-mixed: 15; English control: 5.
- Easy: 30; medium: 20; hard: 0.
- Train: 20; validation: 10; test: 20.
- Machine-generated prompts: 50.
- Unreviewed prompts: 50.
- Structural validation passed; linguistic correctness remains unverified.

### 3. Model Verification

- Enabled models: 2.
- Cloud model: gemini_flash_lite.
- Local model: qwen3_8b.
- Ollama model availability confirmed: qwen3:8b, 5.2 GB.
- Gemini API key presence confirmed; authentication was not tested by the audit.

### 4. Recovery Experiment

| Metric | Result |
|---|---|
| Run ID | recovery_001 |
| Recorded requests | 4 |
| Failed requests | 0 |
| Technical success rate | 100% |
| Truncated responses | 1 |
| Truncation rate | 25% |
| Unknown costs | 2 |
| Unknown cost proportion | 50% |

These results represent a small technical smoke test, not a formal model-quality benchmark. Technical success does not establish answer correctness.

### 5. Outstanding Warnings Register

| ID | Warning | Required action | Status |
|---|---|---|---|
| W01 | Native review labels | Review 45 non-English prompts | Open |
| W02 | Result limitations | Track truncation and unknown costs during benchmarking | Open |
| W03 | Manual documentation consistency | Review documentation changes and final corrections | Review in progress |
| W04 | Clean working tree | Controlled staging and commit | Open |

Warnings are not equivalent to failed automated tests. They identify limitations and outstanding work.

### 6. Verification Limitations

- Live failed-request recovery remains unverified.
- Independent reproduction of the pinned environment remains pending.
- Current provider authentication and available quotas are not established by the audit.
- Native-speaker review remains pending.
- Unknown API costs must not be treated as zero.
- Recorded latency excludes earlier attempts and retry delays.
- Automated tests do not establish research novelty or model quality.
- Audit counts do not represent project completion percentage.
- The basic credential scan is not a comprehensive security audit.

### 7. Next Actions

- Complete final documentation review.
- Review environment template and stage approved files.
- Commit and push verified changes.
- Execute the full 50-prompt, two-model pilot experiment.
- Inspect pilot results and preserve raw outputs.
- Integrate and evaluate the offline router prototype.
- Perform preliminary token-cost analysis.

### 8. Git Checkpoint

- Local commit at verification: 804edff.
- Remote-tracking commit at verification: b82c197.
- Documentation changes were uncommitted at the time of verification.

## Pilot Experiment and Offline Router Checkpoint - December 20, 2026

- Pilot dataset: 50 prompts across five intents.
- Experimental requests: 100; successful: 100; failed: 0; truncated: 8.
- Offline router prototype and replay completed.
- Preliminary token analysis completed; six corrected V3 reports.
- V2 and V3 reports verified byte-identical.
- Research documentation corrections: 6/6 verified.
- Automated tests: 194 passed.
- Project audit: 79 PASS, 5 WARN, 0 FAIL.
- Basic credential scan: 28 files passed.
- Native-speaker review and response quality evaluation remain pending.
- Raw experimental logs retained locally.
