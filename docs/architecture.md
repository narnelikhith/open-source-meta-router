# System Architecture

## 1. System Overview

The Open-Source Meta Router for LLMs aims to select suitable language models based on predicted response quality, cost, latency, language, script and task complexity.

The system consists of an offline experimentation pipeline and a proposed online intelligent routing pipeline. The experimentation foundation is implemented; learned routing remains planned.

## 2. High-Level Architecture

```mermaid
flowchart TD
    A[User Prompt] --> B[Language and Script Detection]
    B --> C[Task and Difficulty Detection]
    C --> D[Multilingual Embeddings]
    D --> E[Quality Prediction]
    E --> F[Model and Rewrite Selection]
    F --> G[LLM Generation]
    G --> H[Response Validation]
    H --> I{Accepted?}
    I -->|Yes| J[Final Response]
    I -->|No| K{Fallback Available?}
    K -->|Yes| F
    K -->|No| L[Controlled Failure]
    J --> M[Request Logs]
    L --> M
    M --> N[Router Auditor]
    M --> O[Model Usage Monitoring]
```

This diagram represents the proposed end-state architecture, not the current implementation.

## 3. Offline Experimentation Pipeline

```mermaid
flowchart TD
    A[Multilingual Dataset] --> B[Dataset Validation]
    B --> C[Model Sweep]
    C --> D[Raw Results]
    D --> E[Experiment Inspection]
    D --> F[Quality Evaluation]
    F --> G[Evaluation Dataset]
    G --> H[Intent-Level Split]
    H --> I[Model Training and Validation]
    I --> J[Routing Policy]
    J --> K[Held-Out Evaluation]
    H --> K
    K --> L[Research Report]
```

### 3.1 Dataset

The pilot contains 50 prompts covering Telugu, Tamil, Hindi and English. The initial benchmark target is 300 prompts, with approximately 1500 prompts as a stretch goal, across native, Romanized, code-mixed and English control forms.

Tasks include casual chat, factual questions, summarization, translation and reasoning.

### 3.2 Dataset Validation

Pydantic-based validation checks required fields, identifiers, language and script constraints, intent consistency, duplicate records and dataset coverage. Native-speaker review remains necessary.

### 3.3 Model Sweep

The current experiment supports Gemini 3.1 Flash Lite through Google and Qwen3 8B through Ollama. The initial benchmark targets three to four models, with five to seven models as a stretch goal, subject to free-tier quotas and local hardware capacity.

The runner records model outputs, tokens, reported cost, final-attempt latency, finish reasons, retries, errors and experiment settings.

### 3.4 Experiment Inspection

The inspector reports technical success, failures, truncation, token usage, latency, known costs and unknown costs. Technical success does not establish response quality.

### 3.5 Quality Evaluation

A planned LLM judge will evaluate correctness, relevance, language fidelity, completeness and clarity. Approximately ten percent of evaluations will receive human verification.

### 3.6 Router Training

Language, script, task, difficulty and multilingual embeddings will serve as candidate features. Historical model outcomes will provide training targets. Dataset splitting will occur at intent level to reduce leakage.

## 4. Online Routing Pipeline

```mermaid
flowchart TD
    A[User Prompt] --> B[Detect Language and Script]
    B --> C[Determine Response Language]
    C --> D[Extract Features]
    D --> E[Predict Model Quality]
    E --> F[Evaluate Model and Rewrite Options]
    F --> G{Eligible Under Constraints?}
    G -->|Yes| H[Execute Selected Model]
    G -->|No| L[Controlled Failure]
    H --> I{Response Accepted?}
    I -->|Yes| J[Return Response]
    I -->|No| K{Fallback Available?}
    K -->|Yes| F
    K -->|No| L
    J --> M[Record Outcome]
    L --> M
```

### 4.1 Language and Script Detection

IndicLID and fastText are candidate tools for language identification. Support for additional Indian languages may be added later.

### 4.2 Response Language Selection

Explicit user language preferences take priority. Translation requests must preserve the requested target language.

### 4.3 Feature Extraction

Multilingual sentence embeddings and lightweight task classification are proposed for representing incoming prompts.

### 4.4 Routing Policy

The proposed utility function is Utility = wq * Q - wc * C - wl * L, where Q is predicted quality, C is normalized estimated cost and L is normalized estimated latency. Weights represent user preferences.

Unavailable models and options exceeding configured constraints must be excluded. Unknown cost must not be treated as zero.

### 4.5 Model Usage Monitoring (Planned)

The monitoring component will aggregate recorded requests, model selection frequency, reported token consumption, known API costs, final-attempt latency, failures and retries.

Benchmark statistics and actual online routing statistics must remain distinguishable. Online request logging is required before real user usage can be monitored.

Configured request and token limits must not be presented as actual remaining provider quotas. Quota-aware routing is an optional enhancement dependent on reliable provider information.

## 5. Route-and-Rewrite Mechanism

The router will evaluate whether preserving the original prompt or converting between native and Romanized forms improves model performance.

Rewriting must preserve meaning, instructions and the requested response language. Benefits must be demonstrated experimentally before making quality or cost-saving claims.

## 6. Response Validation and Fallback

Response validation will check empty outputs, provider errors, truncation, language consistency and basic instruction compliance.

Failed validation may trigger a bounded fallback to another eligible model. Retry limits, latency constraints and cost budgets must be respected.

These checks cannot guarantee factual correctness. Cumulative fallback cost and latency accounting remain planned.

## 7. Router Auditor

The router auditor is a planned component. It will test whether routing provides measurable benefits over simpler strategies for a given set of requests. It has not yet been implemented.

### 7.1 Purpose

The auditor answers the following research question:

For a given set of requests, would an intelligent routing policy outperform simpler model-selection strategies in response quality, inference cost, and latency?

The auditor will also investigate whether selecting different model-and-rewrite combinations provides additional benefits.

### 7.2 Inputs

- Authorized and anonymized request logs, or benchmark prompts and their recorded results.
- A list of candidate models and their configurations.
- Supported prompt rewriting actions.
- A dated model pricing table, which is planned but not yet implemented.
- Routing policies to compare, including the learned router when available.
- Quality scores for candidate responses from the evaluation pipeline.
- Recorded token consumption and latency measurements.
- User response language requirements, where applicable.

### 7.3 Workflow

```mermaid
flowchart TD
    A[Request Logs and Benchmark Results] --> B[Identify Candidate Model and Rewrite Actions]
    B --> C{Comparable Outcomes Available?}
    C -->|Yes| E[Collect Candidate Outcomes]
    C -->|No| D[Replay Missing Candidate Actions]
    D --> E
    E --> F[Score Candidate Responses]
    F --> G[Evaluate Routing Policies]
    G --> H[Compare Baselines]
    H --> I[Quality Analysis]
    H --> J[Cost Analysis]
    H --> K[Latency Analysis]
    I --> L[Statistical Evaluation]
    J --> L
    K --> L
    L --> M[Audit Report]
```

1. **Identify candidate actions.** Determine eligible combinations of language models and prompt rewriting actions.

2. **Collect outcomes.** Use existing benchmark results when comparable outcomes are available for the required candidate actions.

3. **Replay when needed.** Evaluate missing candidate actions under controlled and recorded experimental settings.

4. **Score outcomes.** Apply the documented quality evaluation rubric to candidate responses.

5. **Evaluate routing policies.** Determine which candidate action each routing policy would select using only information available before inference.

6. **Compare baselines.** Aggregate response quality, cost, latency, and technical success for each policy.

7. **Statistical evaluation.** Estimate uncertainty and evaluate whether observed differences are meaningful.

8. **Generate report.** Produce an audit report containing results, experimental conditions, and limitations.

### 7.4 Baselines

| Baseline | Description |
|---|---|
| Best single model | The fixed model selected using validation data under the chosen objective |
| Cheapest adequate model | The lowest-cost eligible model expected to meet a predefined quality threshold |
| Rule-based router | Model selection using fixed language, script, difficulty, or task rules |
| Learned router | Model selection using trained quality prediction models |
| Learned router with rewriting | Joint selection of a language model and prompt rewriting action |
| Oracle router | The best observed eligible action for each request under the chosen objective |

The oracle represents an idealized retrospective upper bound within the evaluated candidate set.

It cannot be used as a practical routing policy because actual candidate outcomes are unavailable before inference.

Baseline selection, quality thresholds, and routing weights must be established using training or validation data rather than the held-out test dataset.

### 7.5 Planned Outputs

The auditor will report:

- Average response quality for every routing policy.
- Direct API cost for every policy when available.
- Average and median response latency.
- Technical success and failure rates.
- Truncation rates.
- Input and output token consumption.
- Quality retained relative to the best single-model baseline.
- Cost saved relative to the selected baseline.
- Performance gap relative to the oracle.
- Benefits and limitations of prompt rewriting.
- Results grouped by language, input form, difficulty, and task.
- Confidence intervals when the sample size supports meaningful estimation.
- Model versions, generation settings, pricing dates, and replay costs.

Quality retention and cost savings will be calculated only when the relevant baseline values are available and non-zero.

Statistical comparisons should preserve matched intent groups. Bootstrap confidence intervals may be calculated by resampling intent groups rather than individual multilingual prompt variants.

### 7.6 Validity Requirements

- Counterfactual comparisons require comparable outcomes for the candidate actions being evaluated.
- Logs containing only the selected model's response are insufficient for complete counterfactual evaluation.
- Router evaluation must use held-out intents that were not used during training or policy tuning.
- Equivalent multilingual prompts must remain within the same dataset split.
- Routing decisions must use only information available before model execution.
- Replays must preserve the original task, meaning, and requested response language.
- Generation settings should be comparable wherever supported by the candidate providers.
- Provider-specific configuration differences must be recorded.
- Unknown costs must not be treated as zero.
- Policies with incomplete cost information must be reported separately or clearly identified as having incomplete cost estimates.
- Local inference cost must distinguish direct API charges from hardware and electricity expenses.
- Failed and truncated responses must remain in the analysis under a documented evaluation policy.
- Automated quality scores must be checked against human review before strong multilingual quality claims are made.
- Small samples must be reported with appropriate uncertainty and limitations.
- Rewriting actions must be evaluated experimentally before claiming that they improve response quality or reduce cost.

### 7.7 Data Handling and Privacy

- User request logs may contain personal or confidential information.
- User requests must not be collected without appropriate authorization.
- Sensitive information must be removed or anonymized before logs are retained, shared, or replayed.
- Logs must not be sent to third-party model providers without appropriate permission.
- API keys, passwords, access tokens, and other credentials must never appear in logs or reports.
- Anonymized experimental records and replayed responses must be preserved without modification after recording.
- Experimental records must remain traceable to their corresponding prompt identifiers, model configurations, and rewriting actions.
- Private user logs must not be committed to a public GitHub repository.
- All retained experimental data must follow applicable privacy and data retention requirements.

### 7.8 Limitations

- Audit results describe the sampled requests and evaluated candidate actions under specific experimental conditions.
- Model updates, provider changes, and pricing changes may affect future results.
- Replay introduces additional inference costs.
- Replayed responses may differ from the original live responses.
- Model outputs may vary even when generation settings remain unchanged.
- The reliability of the audit depends on the quality of the evaluation rubric and scoring method.
- Local and cloud latency measurements depend on different execution environments.
- Current recorded latency excludes earlier failed attempts and retry delays.
- Future end-to-end routing evaluation must include cumulative fallback costs and latency.
- Automated pricing calculation and time-to-first-token measurement are not yet implemented.
- The initial 50-prompt pilot is insufficient for strong conclusions about routing performance.
- The auditor cannot guarantee that results will generalize to unseen languages, tasks, or real-world traffic.

### 7.9 Implementation Status

| Component | Status |
|---|---|
| Prompt dataset | Implemented |
| Dataset validation | Implemented |
| Model sweep | Implemented |
| Raw response recording | Implemented |
| Results inspection | Implemented |
| Quality scoring | Planned |
| Dated pricing table | Planned |
| Candidate action replay | Planned |
| Rewrite action evaluation | Planned |
| Routing policy comparison | Planned |
| Statistical evaluation | Planned |
| Automated audit report | Planned |

The router auditor will be implemented after the model evaluation pipeline, quality scoring mechanism, and initial routing policies are available.

## 8. Data Storage and Repository Structure

| Directory | Purpose |
|---|---|
| data/prompts/ | Multilingual prompt datasets |
| data/outputs/ | Raw experiment results |
| data/scores/ | Quality evaluation scores |
| configs/ | Model and experiment configurations |
| runs/ | Experiment metadata |
| src/ | Implementation code |
| tests/ | Automated tests |
| docs/ | Project documentation |
| notebooks/ | Research and analysis |

Data records use UTF-8 JSONL. Raw results are preserved except during documented incomplete-record recovery. API keys and private user information must not be committed.

## 9. Technology Stack

| Technology | Purpose | Status |
|---|---|---|
| Python 3.12 | Core implementation | Implemented |
| uv | Environment management | Implemented |
| Pydantic | Dataset validation | Implemented |
| Google GenAI | Cloud model integration | Implemented |
| Ollama | Local model execution | Implemented |
| PyYAML | Configuration | Implemented |
| pytest | Automated testing | Implemented |
| scikit-learn | Router training | Planned |
| Sentence Transformers | Multilingual embeddings | Planned |
| IndicLID or fastText | Language detection | Planned |
| pandas and NumPy | Experiment analysis | Planned |
| Matplotlib | Research visualization | Planned |
| Python standard library and JSONL | Usage statistics aggregation | Planned |
| Streamlit | Lightweight demonstration interface and usage dashboard | Optional |
| SQLite | Persistent usage storage if required | Optional |

## 10. Implementation Status

- [x] Repository structure
- [x] Dataset and results schema
- [x] Initial 50-prompt dataset
- [x] Dataset validation
- [x] Gemini and Ollama integration
- [x] Experiment runner and inspector
- [x] Interrupted-run recovery verified through automated tests
- [ ] Live recovery verification
- [x] Concurrent run protection
- [x] Automated regression testing completed at the previous verification checkpoint
- [x] Initial experiment smoke test
- [ ] Native-speaker dataset review
- [ ] Complete pilot experiment
- [ ] Rule-based routing baseline
- [ ] Quality evaluation
- [ ] Token-cost analysis
- [ ] Language detection and embeddings
- [ ] Learned routing policy
- [ ] Route-and-rewrite mechanism
- [ ] Response validation and fallback
- [ ] Router auditor implementation
- [ ] Model usage monitoring and aggregation
- [ ] Optional usage dashboard and application interface
- [ ] Optional quota-aware routing
- [ ] Final research evaluation

## 11. Current Limitations

- The pilot contains only 50 prompts across five underlying intents.
- Native-speaker review remains pending.
- Only two models are currently integrated into the experiment.
- Full pilot benchmarking remains pending.
- Gemini monetary cost is currently unknown.
- Local model cost excludes hardware and electricity expenses.
- Recorded latency represents the final attempt rather than cumulative retry latency.
- Time to first token is not yet implemented.
- The inspector creates persistent lock sidecar files and currently imports the runner locking function.
- The intelligent routing model has not yet been trained.
- Independent reproduction of the pinned environment remains unverified.
- The project operates under a zero additional expenditure constraint.
- Benchmark expansion depends on free-tier quotas and local hardware capacity.
- Revised benchmark targets remain subject to faculty approval.
- Complete experiment manifests and immutable model-version tracking remain planned.
- Recorded token usage and costs may exclude earlier retry attempts.
- Actual provider quota availability is not currently monitored.
- Research novelty remains subject to literature comparison and experimental evaluation.

## 12. Related Documentation

- [Project README](../README.md)
- [Dataset and Results Schema](schema.md)
- [Model Configuration](../configs/models.yaml)
- [Contribution Guidelines](../CONTRIBUTING.md)
- [Project Verification Script](../scripts/verify_project.py)
- [Project Verification Log](verification_log.md)
