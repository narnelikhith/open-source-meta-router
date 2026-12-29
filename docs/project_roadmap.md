# Open-Source Meta Router for LLMs — project roadmap

**Planning baseline:** 29 December 2026
**Project alias:** JH-Router (Joint Intelligence Hub), optional.
**Repository:** https://github.com/narnelikhith/open-source-meta-router

This is the controlling development roadmap. It consolidates the original
project objective, the project owner's supplied improvement plan, the earlier
repository review, and the verified DS06 dataset checkpoint. Update
[project_status.md](project_status.md) after each completed milestone. Do not
restart the project or silently remove an agreed research objective. Proposals,
implementation, automated verification and experimental evidence are different
states.

## 1. Purpose and definition of success

Route a multilingual user's request to an eligible LLM that is predicted to
provide an acceptable answer at the desired cost and latency. Rather than always
sending everything to a frontier model, choose among local and cloud models.
Where appropriate, also choose whether to transform the writing script before
inference. An independent auditor should tell a team whether routing is useful
on its own workload, including the possibility that a single model is better.

The research contribution is the combination of:

1. A versioned, paired multilingual Indic benchmark with independently assessed
   language quality, accurate task references and transparent provenance.
2. A reproducible sweep of heterogeneous LLMs, with quality, token use, latency,
   cost and failure measurements.
3. A learned, resource-aware model selector that makes decisions before the
   candidate answers are known.
4. Joint selection of model and meaning-preserving script transformation.
5. An independent router auditor, including a recommendation against routing
   when evidence does not support it.

Support safe fallback, explanations, user modes, privacy constraints, drift
monitoring and a practical API/dashboard. A credible negative result is a
successful research outcome; superiority is a hypothesis, not a release promise.

### Research questions

| ID | Question | Primary evidence |
|---|---|---|
| RQ1 | Does learning to route beat the best eligible single LLM under a fixed budget? | Held-out intent-level quality/resource comparison, uncertainty intervals |
| RQ2 | How do native, Romanized and code-mixed forms affect input tokens, cost and fidelity? | Paired per-intent, per-model analysis and strictly transliterated control pairs |
| RQ3 | Does selecting both a model and rewrite improve cost, quality or latency? | Original-only vs rewrite-only vs joint routing ablations, including overhead |
| RQ4 | How reliable are automated judges for Telugu, Tamil and Hindi? | Blinded, stratified human checks; agreement, error and bias by group |
| RQ5 | Does confidence-based fallback improve reliability without excessive resource use? | Failure/escalation experiments, full-chain latency and cost |
| RQ6 | How well does the router generalize to previously unseen intents? | Locked test set, grouped validation, per-language/task estimates |

The earlier review identified RouteLLM (arXiv:2406.18665), RomanSetu
(ACL 2024, anthology ID 2024.acl-long.833) and LLMRouterBench
(arXiv:2601.07206) as related work. Verify bibliographic details, methods and
current literature before making any novelty claim in RES01. Model routing and
romanization are not novel individually. The proposed joint decision under
measured resource constraints is a research hypothesis whose novelty must be
established, not advertised as first-of-its-kind.

## 2. Scope, dataset and experimental contracts

### Dataset target

The agreed concrete target is 150 independent intents × 10 forms = 1,500
records *including* English controls (1,350 Indic + 150 English). The original
50-prompt INT001–INT005 pilot is separate and remains unchanged. Do not count
its five intents twice. The seven task families are chat, factual,
summarization, translation, reasoning, mathematics and coding. Keep a balanced
spread of easy, medium and hard questions, with each task represented in every
split. For each intent: Telugu, Tamil and Hindi in native, Romanized and
code-mixed forms plus a single English control. Romanized and code-mixed are
currently Latin-script forms in the existing project schema; distinguish them
by language content, not just Unicode ranges.

| Split | Current intents / prompts | Additional intents / prompts | Target intents / prompts |
|---|---:|---:|---:|
| Train | 42 / 420 | 42 / 420 | 84 / 840 |
| Validation | 9 / 90 | 9 / 90 | 18 / 180 |
| Test | 9 / 90 | 39 / 390 | 48 / 480 |
| Total | 60 / 600 | 90 / 900 | 150 / 1,500 |

Preserve current intent IDs INT006–INT065 and their assignments; allocate
INT066–INT155 for the new 90 intents. A proposed task distribution is 20
intents for each of chat, factual, summarize, translate and reasoning, and
25 each for math and coding (150 total). Confirm the detailed allocation and
difficulty balance before generation. Retain split seed/configuration;
allocate entire intents, not individual language variants. Record new source
intent files, exact dataset SHA-256, schema, expansion manifest, licenses and
correction decisions. Never edit a frozen dataset or relabel old response logs
as a newer dataset.

### Quality gates

- Structural validation: 600/600 for V3; 1,500/1,500 for the expanded candidate,
  full ten-form matrix, unique IDs, valid references and translation metadata,
  UTF-8, byte-reproducible generation.
- Leakage: zero exact/normalized duplicates and same-intent cross-split
  overlaps; investigate lexical near-duplicates and semantic near-duplicates,
  including paraphrases in multiple languages. A zero lexical audit does not
  prove semantic independence.
- Language: validate semantic equivalence, grammar, naturalness, form,
  negation, named entities, numbers, task constraints and answer/reference
  accuracy. Western numerals and technical literals can legitimately occur in
  native text. Do not label awkward formal translations as natural without
  evidence. Check the user's expected output language separately.
- Translation records: distinguish instruction language/script, source passage
  language and target language. Preserve source passage/target language in
  every rendering; for routing detection, inspect the instruction separately.
- Native/Romanized pairs sometimes differ in vocabulary/register. Evaluate
  semantic variants for overall usability and an additional literal
  transliteration subset for a controlled script-effect experiment.
- Independent linguistic review is separate from judge-score verification.
  AI-assisted review is not human review. Keep reviewer IDs pseudonymous,
  statuses honest and annotations bound to the relevant dataset hash. Never
  claim that a V2 review certifies edited V3 prompts.

**Proposed review gate:** independently review all 68 changed V3 records and
a stratified sample of the remaining V3 records (at least 10%, rounded up,
covering every language/form/task where possible), plus every flagged or
ambiguous record. For the expanded benchmark, aim for independent fluent
review of all held-out intent forms, edited and flagged records, and a
stratified sample of train/validation. Prefer full independent review if
resources allow. Track actual coverage by segment, record disagreements,
and adjudicate substantive errors; if review capacity is insufficient,
release only explicitly labeled candidate/provisional findings or a narrower
validated subset with the missing coverage disclosed. A reviewer who merely
accepts an AI suggestion is not automatically an independent reviewer.

## 3. Benchmark protocol

### Candidate roster and runs

Target 5–7 distinct models: one frontier API model, two inexpensive API
models, at least one Indic-focused model and one or two small open models
(Ollama preferred; keep existing LM Studio results as historical evidence).
Some categories may overlap; require actual distinct model versions and
include meaningful local/cloud capability diversity. Select the exact
available models and prices at execution time, not by an unverified claim
in this roadmap. Keep the four-model pilot as a reproduction/reference set.

- Start with a small V3 smoke/calibration sweep, then an expanded four-model
  benchmark, then the agreed final roster. Full 1,500 × 5–7 roster = 7,500–
  10,500 primary responses before repetitions and rewrites. Plan API spend,
  storage, hardware and runtime first; get approval for paid execution.
- Record dataset hash, prompt ID, model and version, provider, exact
  configuration/temperature/max tokens, settings hash, run/repeat IDs,
  timestamp, input/output tokens (provider reported vs estimated distinguished),
  cost/pricing provenance, wall-clock latency, time to first token where
  supported, finish reason, retries, errors, raw outputs. Retain failed
  requests in logs and report completion/failure separately. Resume safely
  without duplicate request IDs or accidental re-billing.
- Freeze a price snapshot with input/output rates, currency, units, date and
  citation. Separate real charges from estimates; unavailable cost is unknown,
  not zero. Local inference has no direct API charge, not zero total cost.
  Measure/report runtime and hardware; include electricity/resource estimates
  only under stated, measurable assumptions. Track routing, embedding,
  rewriting, judging, retries and fallback separately; include serving-side
  overhead in end-to-end cost and latency. Keep offline research cost distinct
  from serving cost.
- Document local hardware, quantization, runtime/backend, acceleration,
  warm/cold start and concurrency; record provider settings and model revisions.
  Use comparable run conditions and repeats on a predeclared representative
  subset; report mean/median/p95 latency, failures and variability.
- For each script/form and task, compare input-token counts, answer lengths,
  token ratios vs English, quality, fidelity, measured/estimated cost. Different
  tokenizers are not equal units of work; compare within model first and avoid
  interpreting verbose output as input-script overhead.

### Quality scoring and human judge verification (DS07)

Use task-specific rubric versions and retain quality on a 0–1 scale, with
task adherence, language fidelity and safety recorded separately. Use
deterministic math/exact checks and sandboxed, resource-limited tests for
code where appropriate; never execute arbitrary generated code on the host
with access to secrets/network. Verify references and judge prompts. Use
two independent LLM judges where practical (or a second judge on a
predeclared disagreement/validation sample); avoid self-judging bias,
anonymize model identity and randomize display order. Delimit model outputs
as untrusted text to prevent judge prompt injection. Do not evaluate
human-verified quality by averaging uncalibrated judge scores blindly.

Independently human-score approximately 10% of model answers, stratified by
language, form, task, difficulty, model and score/disagreement range. Record
sampling seed, coverage and selection probabilities. At full scale this is
roughly 750–1,050 individual answer checks before repetitions. Arrange
speaker-capable reviewers; include an overlapping blinded subset so
inter-rater agreement is measurable. Calibrate on a pilot not the locked
test results; report agreement (e.g., MAE and rank correlation for scores,
weighted agreement for ordinal categories), uncertainty and subgroup
disagreement. Label the human-reviewed sample, log disputed cases and
adjudication, and revise the rubric before the full sweep. If automated
judge reliability is weak, qualify conclusions or use more human/objective
evaluation. Do not confuse 10% response verification with prompt review.
Any concrete acceptance threshold and rubric weighting must be predeclared
before the final evaluation, not chosen after examining its results.

### Comparison rules

Freeze intent splits before training. Fit vectorizers, scalers, model
selection, quality tolerance and calibration on training/validation only.
Do not use answer/reference/score, test intent identifiers, gold task or
language features unavailable to production as inference features. For
benchmark “gold-feature” ablations, label them explicitly as diagnostic,
not deployable. Group all variants of an intent during cross-validation.
Use intent-level bootstrapping or another justified clustered interval;
do not treat 10 variants as 10 independent observations. Use paired
differences, report uncertainty, sample sizes and practical effect sizes;
report subgroup results with sufficient denominators. Keep test results
locked until final evaluation; no tuning against the test split.

Evaluate under the same eligible roster, privacy and budget constraints:

| Baseline | Definition |
|---|---|
| Random | Reproducible seeded random selection among eligible models |
| Cheapest / fastest | Resource-first policies with known applicable costs or latencies |
| Best single | Pick the fixed model on validation data; report held-out performance |
| Rule-based / script-based | Predeclared task/language/script heuristics |
| Learned router | Predict outcomes before inference, no rewrite |
| Fixed model + rewrite / rewrite-only | Isolate rewriting from model choice |
| ML router + adaptive rewrite | Joint model/transform selection |
| Oracle | Retrospective best feasible action using known outcomes; upper-bound diagnostic only |

Compare routers for quality, resource use, latency and failure rate,
including Pareto frontier and quality at matched budget; compare local-only,
cloud-only and hybrid policies. Report full costs where known and request
quotas when they are not. An unconstrained winner is not a fair baseline
for a constrained router. Never conclude that routing is beneficial merely
because the oracle is better. Report both negative and positive findings.

## 4. System architecture and model-selection policy

```mermaid
flowchart TD
  A[User prompt and preferences] --> B[Local prompt analysis]
  B --> C[Language, script, task, complexity, length and output target]
  C --> D[Eligibility: privacy, budget, availability and context]
  D --> E[Original and safe rewrite candidates]
  E --> F[Predict quality, cost, latency and uncertainty per eligible action]
  F --> G[Choose model and transform]
  G --> H[Local or cloud inference]
  H --> I{Response usable?}
  I -- Yes --> J[Return response and routing explanation]
  I -- No --> K[Bounded eligible fallback or explicit failure]
  K --> J
  J --> L[Consent-aware metrics and logs]
  L --> M[Auditor, drift checks and validated retraining]
```

A routing action is (model, input transform). The original prompt is always
an option, when eligible. Use local Unicode script inspection and IndicLID or
fastText for language identification, multilingual sentence embeddings,
task/complexity and context-length features. Detect or abstain on
uncertain cases; distinguish mixed-script content from Romanized language.
Never detect output language solely from the prompt script, especially for
translation.

Predict expected quality (and/or calibrated probability of an acceptable
answer), cost and latency per model/action. Compare two selection approaches:
(a) require predicted quality within a validation-selected tolerance of the
best eligible model or an absolute quality floor, then minimize cost or
latency; (b) normalized multi-objective utility
`S = w_q * Q - w_c * C - w_l * L`.
Here Q, C and L are predicted quality, normalized cost and normalized
latency. Fit normalization with training data, choose declared weights
using validation, and report which policy is used. Constraints are hard
eligibility requirements, not merely penalty weights. Do not normalize
unknown cost to zero. Use uncertainty and deterministic tie-breaking.

Model experiments: character TF-IDF + Ridge regression (lightweight
baseline), Logistic Regression for acceptable-answer probability, Random
Forest, XGBoost and multilingual Sentence Transformers embeddings +
regression/classification. Fit compact models before attempting more complex
methods. Do not train a new LLM; small effective training sample size is a
risk. Compare out-of-intent prediction error and actual held-out routing
outcomes; choose the simplest adequate predictor.

## 5. Development milestones and acceptance criteria

Phases below follow the agreed DS06, DS07, BM01, ML01–ML03, RW01–RW02,
AU01, SYS01, APP01 and RES01 identifiers. Their estimates/criteria are
proposed planning decisions, not claims of completed work. Use small,
versioned commits. Gates can block claims while independent routine
development continues. Every milestone needs tests, evidence and documented
limitations before it is marked verified.

### Phase 1 — Research foundation (weeks 1–3, indicative)

#### DS06 — Dataset correction, verification and expansion (critical; in progress)

Work:
- Integrate and verify the V3 candidate (completed automated checkpoint;
  see [project_status.md](project_status.md)).
- Secure private review artifacts and regression-test the review tooling,
  including Windows CSV line endings, full versus language-filtered export,
  English controls, fingerprint mismatch, annotation validation and
  coverage counting. Publish only tested infrastructure and safe aggregate
  evidence. Do not include private records or experiment logs in Git.
- Obtain the independent V3 linguistic review described in Section 2.
  Adjudicate corrections; regenerate versioned source intents/data,
  manifest and audit; publish evidence with accurate reviewer provenance.
- Expand with 90 new intents, preserve existing splits, perform task,
  mathematical and coding reference checks, lexical/semantic leakage audit,
  and independent review. Freeze a distinct data version with a dataset card
  and immutable manifest before final experiments.

Exit: validated 1,500-record/150-intent target or an explicitly approved
reduced scope; frozen dataset with recorded review coverage, resolved
substantive issues, reproducible inputs, unchanged earlier datasets and
known limitations. A 600-record candidate passing tests is not this exit.

#### DS07 — Judge calibration and independent human checks (critical; pending)

Work: use pilot responses appropriate to the current dataset/rubric;
blind a stratified sample, compare objective and human checks with judge(s),
refine rubric, predeclare metrics and acceptance thresholds. Complete the
full-response 10% human sample as BM01 outputs become available.

Exit: versioned calibrated rubric, sampled human annotations with
provenance, agreement and subgroup analysis; full-scale verification
gate completed or limitations/alternative scoring documented. Never label
AI-assisted prompt decisions as human model-output scores.

### Phase 2 — Benchmarking (weeks 4–5, indicative)

#### BM01 — Expanded multi-model benchmarking (critical; pending full sweep)

Work: reconcile pilot limitations, price/configuration gaps, model versions
and acceleration; small smoke runs; expanded four-model sweep; final 5–7
model roster; repeated subset; task-specific scores, token/cost/latency
tables and failures; DS07 full-sample verification; replayable manifests.
Compare model complementarity and dominance before investing in routing.

Exit: complete eligible action coverage or explicitly reported missing
outcomes, no silently discarded failures, reproducible reports tied to
dataset/run fingerprints, calibrated quality and a measured resource
baseline. Earlier pilot evidence remains historical.

### Phase 3 — Core intelligence (weeks 6–7, indicative)

#### ML01 — Learned routing on real outcomes (critical; prototype only)

Work: reconcile the offline held-out router prototype with the current
repository; preserve already working modules. Implement instruction-aware
language/script detection, task/complexity/context-length features,
multilingual embeddings and compact per-model predictors, trained from
actual BM01 labels. Use quality-tolerance and utility policies. Add unknown
language, missing cost/score, ineligible model and no-action tests.

Exit: versioned model artifacts and training/replay CLI; train/validation/test
separation verified; real held-out comparison against fixed and rule-based
baselines without oracle information; measured quality/resource effects.

#### ML02 — Compare learning algorithms (high; pending)

Work: compare the compact algorithm family in Section 4 with grouped
cross-validation; compare prediction calibration/error and actual routing
regret/utility. Run feature ablations (language, script, task, complexity,
embeddings), report time/model size and choose the simplest adequate model.

Exit: reproducible selection using validation only, locked test evaluation,
confidence intervals, no inflated claims from five pilot intents.

#### ML03 — Cloud-budget-aware routing (high; pending)

Work: predict expected improvement of best cloud vs best local action.
Compare cloud request allowances 0%, 10%, 25%, 50%, 100% plus monetary
budgets where costs are known. Distinguish offline retrospective top-K
allocation from a real online budget policy; implement reserved resources,
hard online quota enforcement, concurrency-safe accounting and eligible
fallback. Log all cloud attempts (including rewrites/judges used during
serving and retries) with a separate definition of user-request budget
and API-call budget. Unknown prices must not be treated as free.

Exit: matched-budget baseline comparisons, no budget violation in
edge/concurrency/retry tests, observed quality/cost curve and meaningful
local-only mode without hidden cloud traffic.

#### RW01 — Paired script sensitivity (high; pending full experiment)

Work: paired native/Romanized/code-mixed vs English per model/task;
quality, fidelity, tokens and cost; explicit instruction/source/target
identification. Add controlled transliteration-only pairs independently
of general semantic variants and preserve public split independence.
Test semantic equivalence and protected entities; report model/script
interactions and uncertainty.

Exit: versioned analysis and controlled paired results, no attribution
of lexical/register changes solely to script; publish token-cost table.

#### RW02 — Adaptive route-and-rewrite (high; pending)

Work: use IndicXlit or a vetted equivalent and a local rewrite pipeline
where privacy requires it. Generate original, Romanized-to-native and
native-to-Romanized candidates (code-mixed only where validated). Preserve
meaning, numbers, names, URLs, code/string literals, negation, language
target, instructions and source passages. Compare output fidelity and
check round-trip/semantic invariants; abstain when ambiguous. Gate
rewrites on safety/quality, log rewrite type, version, time and cost.
Train selection over (model, transform) using observed action outcomes;
avoid benchmark lookup shortcuts and labels unavailable at runtime.

Exit: tested invariant checks and failure/abstention behavior, independent
rewrite-only and original-only baselines, held-out joint-routing evidence
including overhead and output-language fidelity.

### Phase 4 — Reliability (weeks 8–9, indicative)

#### AU01 — Independent router auditor (high; partial offline prototype)

Work: standalone CLI/API that ingests opt-in request logs (versioned,
redacted or synthetic where necessary) and candidate roster, samples/replays
requests against consistent model settings under a cost cap, and produces
fixed-model, cheapest/fastest, rule/ML/rewrite/oracle comparisons. Keep replay
training and held-out evaluation distinct; report missing outcomes, costs,
latency, uncertainty and failure coverage. Analyze script sensitivity and
cloud-budget/quality trade-offs. Wherever possible, compare the user's best
single-model baseline and operating constraints.

Exit: independent reproducible audit report with conclusions such as use a
single dominating model, enable budget-aware routing, selectively rewrite,
or collect more evidence if uncertain. Demonstrate on a genuine permissible
held-out workload (not just synthetic labels); no fabricated benefit.
The auditor remains useful even if learned routing does not win.

#### SYS01 — Privacy, fallback, explanation and drift monitoring (medium; pending)

Work:
- Local-only privacy mode is end-to-end: detector, embeddings, rewrite,
  judging/response validation and eligible fallbacks stay local; no hidden
  cloud calls, no cloud telemetry or sensitive logs. Consent-aware
  request logging, redaction/retention, secrets outside Git and secure
  configuration. Test network-call isolation. Do not promise automated
  detection of all sensitive data.
- Confidence-based escalation: calibrated uncertainty or unacceptable
  predicted quality triggers an eligible stronger model; unsupported tasks,
  timeouts and provider failures trigger bounded fallback. Honor rate
  limits, resource ceilings and privacy; preserve required output language.
  Explicit failure if no safe eligible model exists; prevent infinite loops.
  Measure complete request-chain overhead and failure/recovery.
- Explainable decisions: show detected language/form/task, quality estimate,
  confidence, cost/latency estimate, considered alternatives and constraint
  exclusions; distinguish estimates from actual metrics and do not invent
  model reasoning.
- Drift: periodically replay a fixed verified sentinel set (separate
  from locked final test tuning), track version/pricing/configuration,
  quality, fidelity, token counts, latency and failures; compare to a
  baseline with predeclared trigger and enough data. Flag stale predictors,
  require review/recalibration and provide rollback; no automatic production
  retraining on unvalidated feedback.

Exit: failure injection, quota/privacy isolation and fallback regression
tests, faithful explanation output, drift report and documented
re-evaluation protocol with real observed or explicitly simulated test cases.

### Phase 5 — Application (week 10, indicative)

#### APP01 — API, frontend, dashboard and deployment (medium; pending)

Work: FastAPI service, local/cloud adapters (reuse existing runner where
appropriate), simple React or Streamlit frontend, SQLite initial storage
and optional PostgreSQL later. Provide a text prompt interface, response,
selected model and transform, alternatives, confidence, cost/latency and
explicit policy modes: balanced/custom weights, quality, economy, speed,
privacy local-only and cloud-budget. Ensure server-side enforcement,
validation, credential handling and safe errors. Plotly or equivalent for
dashboard: total requests, selected model usage, language/form distribution,
API expense, p50/p95 latency, actual quality proxies where available,
routing failures, retry/fallback, and measured savings vs a matched
fixed-model policy; show unknown costs clearly. Document local setup,
exportable metrics and a Docker deployment path.

Exit: end-to-end local demonstration with actual configured eligible
models, API contract/integration tests, UI modes that really control
routing, private data handling, dashboard grounded in logs (not mock
statistics labeled as live), reproducible installation and demo instructions.

### Phase 6 — Research and release (weeks 11–12, indicative)

#### RES01 — Final evaluation, paper and open-source release (high; pending)

Work: verify literature/research gap; preregister hypotheses, datasets,
metrics and acceptance thresholds before opening final test; freeze final
artifacts/adapters/versions, run all baselines and ablations, compare
paired uncertainty intervals, analyze failures, reviewer disagreement,
per-language form fairness and resource trade-offs. Record negative findings,
unknown costs, hardware and methodological limitations. Prepare paper/report,
dataset card/model card, reproducibility instructions, architecture,
API and auditor usage docs, licenses, safety/privacy limitations,
contribution guide, clean Git history/release/tag, tests and demonstration.

Exit: complete functional core plus reproducible evidence and independent
quality review (or transparent limitations and clearly scoped candidate
release), artifact hashes and commands, no secrets or private logs,
validated Windows setup and documented supported environments. Claim only
what the evidence demonstrates. Publishable novelty/acceptance is never
guaranteed.

## 6. Risk register and corrective actions

| Risk identified in the original review | Corrective action | Gate |
|---|---|---|
| Only 60 independent intents; nine independent test items | Expand to 150 intents with 48 test intents; paired/clustered evaluation | DS06, ML02, RES01 |
| Machine provenance, linguistic and semantic errors | Versioned corrections, native-speaker decisions, dataset/translation/reference checks | DS06 |
| Leakage through multilingual equivalents | Intent-level split lock and lexical plus semantic near-duplicate review | DS06, ML01 |
| Global pilot dominated by one model (Gemini Flash-Lite) | Validate judge, diverse roster, constrained/local comparison; auditor can recommend no routing | DS07, BM01, ML01, AU01 |
| Pilot judge perfect scores and self-evaluation bias | Blinded stratified human scoring, second judge where practical, calibrated rubric | DS07 |
| Full-text script detection confuses translation source with instruction | Instruction-aware detection and distinct output target; online extraction/abstention tests | ML01, RW01 |
| Unknown API spend, local “zero” cost and unreconciled acceleration | Verified price snapshots, separate direct API/compute cost, latency and hardware accounting | BM01, ML03 |
| Rewriting changes task/meaning or leaks sensitive text | Meaning invariants, independent paired controls, no rewrite on ambiguity, local privacy path | RW01, RW02, SYS01 |
| Simulated or retrospective outcomes mistaken for deployable performance | Real held-out comparison; oracle diagnostic only; no test tuning | ML01, AU01, RES01 |
| Provider drift, failed responses and hidden fallback spend | Sentinel monitoring, confidence escalation, bounded retry and quota accounting | SYS01 |
| Private review/model output files visible as untracked Git files | Local ignore protection, explicit staging, inspect diffs, no secrets/logs in public commits | DS06, SYS01 |
| Originality overstated or time/scope overextended | Updated literature review, prioritize core evidence, defer optional features | RES01 |

## 7. Priority, technology and scope control

Core first: dataset/validation, benchmark and honest judge evaluation,
learned routing, joint route-and-rewrite, independent auditor. Reliability
and explainability are next; then hybrid/local-only, user preferences,
drift and dashboard. Optional semantic caching and feedback-based learning
remain on the backlog, not deleted: enable only after core experiments.
Caching must check model/version, prompt semantics, output language,
freshness, privacy, user context and authorization; measure false hits,
latency and spend. Feedback retraining must use consented, validated labels,
separate test data and versioned model rollback. Both require independent
evaluation; cache hits must not inflate router model quality.

Avoid initial scope creep: training/fine-tuning LLMs, reinforcement
learning, multi-agent orchestration, multimodal voice/image/video,
blockchain, every Indic language and complex enterprise cloud platforms.
Revisit only with an explicit later scope decision.

Existing/proposed stack: Python, PyCharm, Git/GitHub, pytest; retain
scikit-learn and existing runner/adapters; consider XGBoost, Sentence
Transformers, IndicLID/fastText and IndicXlit after fit and license
verification; Ollama for local models, preserve LM Studio pilot context;
FastAPI, React *or* Streamlit, SQLite initially, Plotly, Docker. FAISS is
optional for validated semantic caching. Choose exact compatible versions and
licenses only at implementation; record dependencies and run smoke tests
on the user's Windows hardware before adding heavyweight components.

The six-phase twelve-week timeline is indicative, not guaranteed; judge
review resources, paid model availability, hardware, evaluator reliability
and held-out evidence are gates. Parallelize independent low-risk work
rather than skipping a blocked gate. Keep a running status ledger.

## 8. Working policy and change control

- Instant/low thinking: terminal commands, Git operations, existing tests,
  routine verification; Medium: small fixes and documentation.
- High: substantive corrections, dataset generation, feature implementation
  and debugging; Extra High: important architecture, research design and
  final audit. Recommend the lowest sufficient level for each task. The
  user's model access/usage/reset times are not known; when high reasoning
  is unavailable, proceed on independent routine work and postpone decisions
  requiring careful research reasoning rather than lowering the quality bar.
- Use normal descriptive snake_case filenames. Do not add an assistant brand
  name to project artifacts. Keep accurate provenance and license attribution.
- Implement in the existing project; deliver small patches/explicit file
  changes, test before staging, review `git diff --cached --stat` and
  `git diff --cached --check`, commit only named files. Never stage
  `private_review/`, raw outputs, private scores, API keys or `.env`.
  Use `python -m ...` commands from the activated environment. Preserve
  earlier checkpoints and dataset hashes.
- Log for each milestone: dependency, owner/decision, status, dataset and
  run/version hashes, tests, actual resource and review coverage, limitations
  and next command. Revisit roadmap only with an explicit reason and preserve
  unresolved ideas; use project_status.md for changing execution state.
