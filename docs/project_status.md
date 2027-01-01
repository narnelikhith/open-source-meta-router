# Project status and next actions

**As of 1 January 2027 (IST).** This ledger supplements
[project_roadmap.md](project_roadmap.md). Update it after each checkpoint,
including the exact latest commit hash and supporting terminal results.
Do not equate passing tests with completed research.

## 1. Current checkpoint and evidence

- Active milestone: DS06 — corrected dataset candidate, independent review
  and expansion.
- Repository: `narnelikhith/open-source-meta-router`, main branch.
- Latest owner-confirmed GitHub checkpoint: `ddc445e` (Gnani pilot documentation, following 924 passing Windows tests at the integration checkpoint); `ab373b7` (embedding audit and triage, 842/842 Windows tests); `1f1dc23` (quality audit, 818/818 Windows tests); `71713ba` (full consolidation,
  797/797 Windows tests); `2a0f655` (coding expansion,
  770/770 Windows tests); `0b13d7d` (mathematics expansion,
  724/724 Windows tests); `00bfc42` (reasoning expansion,
  704/704 Windows tests); `dbcf1c2` (translation expansion,
  687/687 Windows tests); `82e7630` (summarization expansion,
  677/677 Windows tests); `5400c19` (factual expansion,
  672/672 Windows tests); `4ad1df2` (chat expansion, 668/668 Windows tests); `d150a97` (full expansion plan,
  664/664 Windows tests); `4e9e5f9` (Git line-ending fix); V5: `5cba148` (661/661 Windows tests); V4: `664208e`.
  Review infrastructure: `b49311c`; roadmap: `37b5bd2`; V3: `5446946`;
  V2: `542b4d0`. V4 and V5 were both pushed successfully.
- Historical base candidate: `data/prompts/multilingual_expanded_v5_candidate.jsonl`.
  SHA-256: `ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e`.
  V4 remains unchanged, SHA-256:
  `0f4ac57fb8607f46fe6f0924c6122d3a65b722b832d97b63259d067fba15dbfb`.
  V3 remains unchanged, SHA-256:
  `e501b658637b5b1011e8438346796de3ecad3c39d72b0e7e6cc4262bea2370eb`.
  V2 SHA-256:
  `229b2a32f60f06174b4a85c73ced382967b8828cf645497d14cb440980ec59e2`.
- Historical V5 base: 60 intent groups, 600 records, 420/90/90 train/validation/test;
  target is 150 intents, 1,500 records including controls. The base alone
  represents 40% of the size target, not overall project completion.
- V3 source review: 205 fingerprint- and row-bound AI-assisted annotations
  (166 accept, 29 proposed corrections, ten uncertain INT037 rows).
  V4 reconciles all 205 with no duplicate/conflicting decisions; 62 changed
  records across 16 intents, 42 text edits and 22 reference edits.
  All 29 proposals incorporated, ten uncertainties adjudicated as one
  common Tamil reference, 23 additional consistency corrections. Zero
  independent human verification; machine provenance and unreviewed
  status on all 600 V4 records.
- V4 verification: 600 valid records; byte-identical regeneration,
  zero intent overlaps/exact/normalized/near duplicates in 83,700
  cross-split comparisons, 658/658 tests (38 new). V3 preserved, and
  all 205 private source annotations verified with the read-only
  manifest verifier. See [V4 review](dataset_v4_review.md). The targeted
  semantic checks are not proof of complete multilingual equivalence.
- Owner-confirmed GitHub review infrastructure includes row-bound
  annotations, strict decisions, deduplication/supersession, reviewer-type
  labels and private output protection. Actual owner Windows result
  was 620/620 tests at `b49311c`. V4 Windows result: 658/658.
- The owner reported 600/600 V4 AI-assisted review coverage, 0% human
  coverage and zero contested prompts. V5 applied two Romanized Telugu
  text fixes and deferred two proposed reference changes. Its 661 tests
  passed on Windows. A targeted AI-assisted recheck of both edits is
  documented in [V5 review](dataset_review_v5.md). Historical V4 coverage
  is fingerprint-bound and is not V5 annotation coverage.
- The full allocation and 90 expansion intent briefs have been authored:
  five chat/factual/summarization/translation/reasoning batches of 120 each,
  a mathematics batch of 150 and a coding batch of 150. Across V5 and the
  seven expansion batches, 1,500/1,500 prompts (150 intent groups) now
  exist, including 150 English controls. This is 100% of the size target,
  not a final frozen or independently verified benchmark.
  See [chat expansion](chat_expansion.md), [factual expansion](factual_expansion.md),
  [summarization expansion](summarization_expansion.md),
  [translation expansion](translation_expansion.md),
  [reasoning expansion](reasoning_expansion.md),
  [mathematics expansion](mathematics_expansion.md), and
  [coding expansion](coding_expansion.md). All 15 new coding reference
  functions have executable fixed and differential cases, input/return
  checks and algorithmic growth probes. A narrow native-script signature
  exception preserves the exact Python function signatures without exempting
  the instructional prose. The complete combined candidate validates with
  the 840/180/480 train/validation/test allocation; the lexical audit
  records zero findings across 640,800 cross-split pairs.
  Coding is now owner-confirmed on GitHub. The full consolidation
  patch introduces a single deterministic candidate
  `data/prompts/multilingual_full_candidate.jsonl` with SHA-256
  `6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406`.
  It verifies all eight component hashes and byte-identical reconstruction
  from the approved intent sources. Full-matrix validation and lexical
  prompt/translation-payload audits pass (zero findings across 640,800
  prompt pairs and 432 translation payload pairs); source records remain
  unchanged. Local regression suite: 797/797 (27 new consolidation cases). See [dataset consolidation](dataset_consolidation.md).
  Owner installation confirmed at 71713ba (797 tests and identical hash).
  [Quality audit screening](dataset_quality_audit.md) now covers every row
  structurally and all 150 English controls at intent level; 136 semantic
  concept pairs flagged, 15 targeted pair notes, 17 unapplied field
  proposals, and 205 historical V3 annotations verified. Local suite: 818
  passing (21 new). The owner also ran private V3/V4 reconciliation:
  805 effective annotations, 540 unique unchanged historical AI-assisted
  acceptance candidates, 42 contested/incomplete prompts, no current
  snapshot accepted labels. These are not current approvals.
  [Embedding audit](embedding_audit.md) adds a pinned CPU E5 encoder,
  separate payload views, development anchors, caching and synthetic
  regression tests. The owner subsequently supplied a real Windows run
  report and its vector caches; the measured post-processing evidence
  is recorded in the follow-on triage report below.
  Final linguistic review, adjudication and freeze remain pending;
  no independent human verification.
- Evidence: [V2 checkpoint](ds06_correction_checkpoint.md),
  [V3 checkpoint](ds06_linguistic_review_checkpoint.md),
  V3 and V4 correction logs/audits/manifests, user terminal results.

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
| Dataset V5 correction artifact | Verified structurally; candidate linguistic | Two additional text edits, 661 owner Windows tests, two deferred reference proposals |
| Dataset review / 1,500-prompt full benchmark | In progress | V4 AI-assisted coverage 600/600, zero independent human coverage; full allocation and 90 new intent briefs prepared; 900 expansion prompts authored; 1,500 complete candidate rows; deterministic consolidation owner-confirmed; quality screening implemented; detailed review, correction adjudication and freeze pending |
| DS06 review infrastructure | Verified (owner checkpoint) | 43 regression cases; 620 total passing at b49311c; V4 read-only manifest verification added |
| DS07 judge and rubric | Candidate | Existing scorer; independent human score verification and calibration missing |
| BM01 model sweep / token analysis | Pilot verified documented; full pending | Four-model pilot; Gnani Evon live smoke verified (10/10 requests, one training chat intent); comparative quality, verified pricing and full roster/sweep needed |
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

## Embedding screening follow-on

The owner supplied a real pinned-model report and three embedding caches.
Post-processing verified 3,176 embedding candidates and a 3,201-pair union
with concept candidates; 414 pairs have the first two review priorities.
Sixty targeted AI-assisted control/payload comparisons are recorded.
All final leakage decisions and dataset quality gates remain open. See
[semantic leakage triage](embedding_triage.md).

## Correction reconciliation follow-on

The corrected unfrozen candidate preserves all 1,500 IDs and metadata.
Of the 17 original field proposals, 11 are applied/refined and six deferred.
Ten explicit Celsius domain clarifications accompany the reference fix;
one English summary reference restores modality. Eleven records changed,
affecting two intent contexts (20 rows); no review approval is inherited.
Lexical audits pass on the revised candidate. A first-pass 414-pair
control screen retains all parent P1/P2 evidence, with 176 related-family
pairs and 13 pairs touching revised contexts. No variant-level clearance
or independent human review was performed. See
[correction reconciliation](dataset_corrections.md).

## Additional Indic provider

The owner confirmed direct Gnani Evon v3.5 API calls. A separate
[Gnani adapter and bounded pilot](gnani_integration.md) add explicit
authentication, reasoning configuration, token and latency logging,
credit opt-in and request limits without changing the default roster.
The owner pushed the adapter at `8e25e93` after 924 passing Windows tests.
The first live pilot completed ten of ten requests with zero failures,
truncations or retries. All ten records and settings hashes were verified;
1,934 reported tokens, mean latency 1,520.4 ms. See
[Gnani pilot results](gnani_pilot_results.md) for detailed language/form
observations and evidence. USD pricing, exact pilot credits, comparative
quality and independent human verification remain pending. This one-intent
smoke test does not replace the corrected candidate semantic screening.

## 4. Immediate next steps (PyCharm on Windows)

The owner pushed `8206d5a` after 873 passing Windows tests, a clean lexical
audit and the 414-pair control screen. The owner subsequently supplied all
five corrected embedding reports and three NPZ files. All 1,740 vectors
were verified against report metadata and the parent cache: exactly 1,730
reused and ten changed INT142 inputs. Complete numerical report, queue
and comparison recomputation succeeded. All 414 priority pairs retain
their prior priority; three payload candidate pairs remain. See
[corrected embedding audit](embedding_revision_audit.md) and the compact
`data/reviews/corrected_embedding_verification.json` evidence.
No independent human verification, confirmed leakage count or freeze.

The owner verified this checkpoint on Windows (933 passing tests) and
pushed `1dd2bd5`. The next [semantic pair review](semantic_adjudication.md)
records 414 priority and 40 targeted lower-priority control comparisons
covering 136 English controls. Thirteen priority pairs have scoped
multilingual observations (21 intent groups, 210 unique records).
Twenty-four shared-skill risks are flagged; 401 priority pairs lack a
new pair-specific variant observation and 5,954 queue pairs lack a
control comparison in this checkpoint. Four linguistic findings remain
deferred. No final leakage verdict, human approval, dataset edit or freeze.

1. Verify the new semantic review report with
   `python -m src.adjudicate_semantic_pairs --check` and run the tests.
2. Carry out remaining targeted variant and linguistic review, resolve or
   document deferred findings, and assess shared-skill-family dependence.
   Do not treat English-control distinctions or diagnostic sampling as
   final cross-language leakage clearance.
3. Record the quality gate and limitations before freezing a candidate.
4. DS07 calibration and BM01 smoke/expanded model sweep (High/Extra High):
   pilot scoring, human score checks, available roster/verified pricing
   and cost approval; then full sweep and sample verification. Routine
   local CLI, tests and Git actions use Instant.
5. Continue ML01–RES01 as defined in the roadmap. During any higher-thinking
   usage limit, work on independent routine steps without skipping
   research or review gates.

## 5. Log template (append per completed milestone)

- Date / milestone / commit hash:
- Work performed and files:
- Dataset, run, model/configuration hash or version:
- Test/audit command and result:
- Human/AI-assisted review coverage and limitations:
- Resource/cost evidence (if relevant):
- Pending decision, owner and exact next action:
