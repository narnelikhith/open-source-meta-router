# Project status and next actions

**As of 29 December 2026 (IST).** This ledger supplements
[project_roadmap.md](project_roadmap.md). Update it after each checkpoint,
including the exact latest commit hash and supporting terminal results.
Do not equate passing tests with completed research.

## 1. Current checkpoint and evidence

- Active milestone: DS06 — corrected dataset candidate, independent review
  and expansion.
- Repository: `narnelikhith/open-source-meta-router`, main branch.
- Latest owner-confirmed GitHub checkpoint: `37b5bd2` (roadmap/status).
  V3 corrections: `5446946`; V2 corrections: `542b4d0`. The owner
  confirmed main and origin/main on the roadmap commit. The review-tool
  changes described below are tested in a working snapshot; the owner must
  verify the local application and record its new commit hash.
- Current candidate: `data/prompts/multilingual_expanded_v3_candidate.jsonl`.
  SHA-256:
  `e501b658637b5b1011e8438346796de3ecad3c39d72b0e7e6cc4262bea2370eb`.
- V2 SHA-256:
  `229b2a32f60f06174b4a85c73ced382967b8828cf645497d14cb440980ec59e2`.
- 60 independent intents, 600 records, 420/90/90 train/validation/test;
  target is 150 intents, 1,500 records including controls. Dataset size is
  40% of target, not 40% overall project completion.
- V2: 100 wording changes (scholarship deadline and Python 3 specification);
  complete AI-assisted assessment in two review passes: 532 accept,
  68 accept with corrections, zero unassessed. V3 implements 56 prompt-text
  and 22 reference corrections across 68 unique records.
- User's PyCharm output: 600 valid V3 records, 83,700 cross-split lexical
  comparisons with zero exact/normalized/near-duplicate findings or intent
  overlaps, 577/577 pytest pass. V3 regeneration matched bytes in the
  working snapshot. Windows multiline CSV comparison fixed with universal
  newline reading in `tests/test_ds06_candidate.py`.
- All V3 records retain machine provenance and unreviewed status; independent
  fluent-speaker validation, semantic leakage review and final freeze
  remain incomplete. V2 AI-assisted coverage must not be carried over as
  independent human approval of V3.
- The review CLI was used on the owner's machine for 600 V2 annotations.
  The hardened replacement adds source-row and metadata binding, filtered
  controls, strict decisions, deduplication/supersession, explicit reviewer
  type and private output protection. Working-snapshot verification: 43
  review regression cases passed, and the full suite passed 620/620.
  The historical 600 V2 AI-assisted annotations remain readable, with
  zero source-row-verified or human-labeled V2 decisions. The owner must
  rerun tests, check ignored paths, and commit the safe files only. See
  [review workflow](review_workflow.md).
- Evidence: [V2 checkpoint](ds06_correction_checkpoint.md),
  [V3 checkpoint](ds06_linguistic_review_checkpoint.md),
  V3 correction log/audit/manifest, user terminal results.

## 2. Historical pilot — not V3 or full-scale results

From [four_model_findings.md](four_model_findings.md): 50 prompts, five
independent intents, four models, 200 answers, one automated judge.

| Model | Judge quality (%) | Mean latency (ms) |
|---|---:|---:|
| Gemini Flash-Lite | 100.00 | 1060.24 |
| Gemma 3 4B | 75.62 | 10017.12 |
| Qwen 3 8B | 77.48 | 27608.80 |
| Gemma 4 E4B | 97.60 | 37141.88 |

Local retrospective oracle: 98.44% quality, 21386.34 ms mean latency
(about 42.42% lower latency than always choosing Gemma 4). This is an
upper-bound diagnostic using observed answers, not a learned router result.
The pilot's Gemini API price is unknown; local hardware/electricity cost
excluded; acceleration/reasoning configuration and judge reliability
are limitations. Gemini dominates the measured unconstrained pilot
metrics; this is why a real budget-constrained and local-only evaluation
is necessary. Do not reuse these pilot figures as expanded-dataset results.

## 3. Implementation register

States: verified = supporting tests/output for the scoped item; candidate =
implemented but a quality/research gate pending; prototype = offline or
partial implementation, production/in-repository verification pending;
pending = not established. This is not an overall completion percentage.

| Item | State | Evidence / outstanding gate |
|---|---|---|
| Repo, schema, expansion, validator, lexical audit | Verified (existing scope) | Core infrastructure and V3 user tests |
| DS06 V3 correction artifact | Verified automated; candidate linguistic | 68 records, 577 tests, independent V3 review missing |
| DS06 native review / 1,500-prompt full benchmark | Pending | 90 additional intents; preserve existing assignments |
| DS06 review infrastructure | Verified in working snapshot; local commit pending | 43 regression cases; 620 total passing; confirm Windows application and safe staging |
| DS07 judge and rubric | Candidate | Existing scorer; independent human score verification and calibration missing |
| BM01 model sweep / token analysis | Pilot verified documented; full pending | Four-model pilot, unknown price, full roster/sweep needed |
| ML01 rule-based routing | Existing preliminary | `src/router_proto.py`; no demonstrated full-scale gain |
| ML01/ML02 held-out learned router | Offline prototype | TF-IDF/Ridge, cost/latency and quality-tolerance, script/fixed/oracle comparison, bootstrap; separately tested on simulated outcomes, not confirmed on user's GitHub or real logs |
| ML03 budget-aware routing | Pending | Cloud quotas and matched budget experiments |
| RW01 paired script sensitivity | Offline prototype / preliminary | Controlled pairs, complete results missing |
| RW02 joint model-and-rewrite selection | Pending | Meaning-preserving candidate generation, measurements and policy |
| AU01 independent auditor | Partial offline prototype | Real held-out log replay and auditable recommendation missing |
| SYS01 privacy/fallback/explanations/drift | Pending | Hard constraints, integration/failure tests, actual monitoring |
| APP01 API/UI/dashboard | Pending | Real integration with eligible local/cloud models |
| RES01 final evidence/paper/release | Pending | All core gates, literature and reproducibility audit |
| Semantic caching and feedback | Optional backlog | Only after core evidence |

Earlier offline extension files include `src/heldout_router.py`,
`src/intent_review.py`, `tests/test_heldout_router.py`, a validator import
fix, README/.gitignore changes and `docs/Router_Review.md`. The earlier
offline snapshot had 574 tests passing (563 baseline + 11). This is not the
user's current 577-test baseline or proof that those additions are committed
to main; reconcile explicitly at ML01/DS06 rather than overwriting working
code. The original review's full-text translation script diagnostic found
42 mismatches out of 80 translation records and zero when scoped to the
structured instruction field; verify on the frozen data, then implement a
runtime instruction-aware solution.

## 4. Immediate next steps (PyCharm on Windows)

Roadmap checkpoint `37b5bd2` is confirmed. The next local work is:

1. Apply the review infrastructure update against the current checkout
   (High for implementation already completed in the working snapshot;
   Instant for local commands). Preserve private annotations and raw
   experiment artifacts. Explicitly stage only the review source, tests,
   ignore policy, and review/status documentation.
2. Confirm the review tests and full suite, then check ignore rules:
   ```cmd
   python -m pytest -q tests/test_review_dataset.py
   python -m pytest -q
   git check-ignore -v private_review/ds06_coverage.json data/outputs/gemma4_pilot_001.jsonl data/scores/pilot_judge_v1.jsonl
   ```
   Expected working-snapshot counts: 43 and 620. Check tracked private paths
   separately: ignore rules do not untrack them. Record the actual Windows
   result and commit hash before marking the local checkpoint complete.
3. Export fresh V3 review sheet(s), not stale V2 annotations (Instant
   commands when tooling is verified; High for linguistic work):
   ```cmd
   python -m src.review_dataset export-sheet --dataset data/prompts/multilingual_expanded_v3_candidate.jsonl --output private_review/ds06_v3_review_sheet.csv
   ```
   Recruit fluent reviewers, provide the proposed review policy/checklists
   and track independent decisions. Review all 68 changed records plus
   stratified sample; adjudicate without treating AI output as human.
   Filtered exports were regression-tested for all four languages; use
   the fresh metadata and follow the review workflow.
4. DS06 dataset expansion (High): plan allocation, author 90 new intents,
   deterministic expansion, review/validate, manifest, lexical/semantic
   audit and references; certify only what is actually reviewed. The
   final 150-intent dataset freeze precedes formal final comparisons.
5. DS07 calibration and BM01 smoke/expanded model sweep (High/Extra High):
   pilot scoring, human verification, available roster/verified pricing
   and cost approval; then full sweep and sample verification. Routine
   local CLI, tests and Git actions use Instant.
6. Continue ML01–RES01 in the order/dependencies defined in the roadmap.
   During any higher-thinking usage limit, work on independent routine
   steps without skipping research or review gates.

## 5. Log template (append per completed milestone)

- Date / milestone / commit hash:
- Work performed and files:
- Dataset, run, model/configuration hash or version:
- Test/audit command and result:
- Human/AI-assisted review coverage and limitations:
- Resource/cost evidence (if relevant):
- Pending decision, owner and exact next action:
