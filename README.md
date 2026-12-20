# Open-Source Meta Router for LLMs

An open-source multilingual LLM routing framework and benchmark focused on Telugu, Tamil, Hindi, and English.

The project investigates whether intelligent model selection can improve response quality, reduce inference costs, and optimize latency. It also explores whether rewriting prompts between Romanized and native scripts can improve model performance or reduce token consumption.

> **Status:** Active research and development. The dataset validation and experimental pipeline are operational. The pilot experiment, offline rule-based router, replay evaluation and preliminary token analysis are completed. Learned routing, quality scoring, script rewriting and the full router auditor remain planned.

## Research Questions

1. Can a learned router outperform the best single-model baseline on multilingual prompts?
2. How does token consumption vary across languages and input forms?
3. Can converting between Romanized and native scripts improve quality or reduce cost?
4. How reliable are automated LLM judges compared with native-speaker evaluations?
5. Can intelligent routing retain response quality while reducing inference costs?

## Project Components

### 1. Multilingual Dataset

- Initial benchmark target: 300 prompts; stretch goal: approximately 1,500 prompts.
- Languages: Telugu, Tamil, Hindi, and English.
- Input forms: native script, Romanized, code-mixed, and English control.
- Task categories: conversation, factual questions, summarization, translation, and reasoning.
- Difficulty levels: easy, medium, and hard.
- Matched intents enable paired comparisons across languages and forms.

The current pilot contains 50 machine-generated prompts across five intents. Native-speaker verification is pending.

### 2. Model Sweep

The initial benchmark targets 3-4 language models, with 5-7 models as a stretch goal, subject to free-tier quotas and local hardware capacity.

Currently supported models:

| Model | Provider | Execution |
|---|---|---|
| Gemini 3.1 Flash Lite | Google | Cloud API |
| Qwen3 8B | Ollama | Local |

The experiment runner records:

- Input and output token counts.
- Direct API cost when available.
- Request latency.
- Model version when available.
- Generation settings.
- Finish reason.
- Retry count.
- Error codes.
- Raw model responses.

### 3. Quality Evaluation — Planned

- Automated LLM-based response evaluation.
- Human verification of approximately 10% of evaluated responses.
- Language fidelity and response quality assessment.
- Agreement analysis between automated judges and human reviewers.

### 4. Token-Cost Study - Preliminary Analysis Completed

- Token consumption by model, language, and input form.
- Tokens per character and word (planned).
- Token usage relative to matched English prompts.
- Direct API cost per 1,000 prompts (planned).
- Separate latency reporting for local and cloud models.

### 5. Intelligent Router — Planned

- Language and script detection using IndicLID or fastText.
- Multilingual prompt embeddings.
- Lightweight machine-learning models for predicting response quality.
- Model selection based on quality, cost, and latency.
- Route-and-rewrite decisions between native and Romanized input forms.

### 6. Router Auditor — Planned

The proposed auditor evaluates routing decisions against alternative model-selection strategies using recorded or replayed requests.

Planned baselines:

- Best single model.
- Cheapest adequate model.
- Rule-based routing.
- Oracle routing.

Statistical comparisons and bootstrap confidence intervals will be used where the dataset size and evaluation design support them.

### 7. Model Usage Monitoring - Planned

- Track model selection frequency and percentage of total routed requests.
- Display reported input, output and total token consumption per model.
- Maintain request history, technical success counts and failure counts.
- Display known API costs and final-attempt latency.
- Distinguish unknown costs and unreported token usage from zero usage.
- Provide visual usage meters and per-model statistics.
- Optionally track configured daily request and token limits.
- Explore quota-aware routing when reliable usage-limit information is available.

The monitoring system will reuse recorded request metadata. Actual provider quota availability is not guaranteed, and configured limits must be distinguished from provider-enforced quotas.

## Current Status

| Component | Status |
|---|---|
| Repository structure | Completed |
| Dataset and results schema | Completed |
| Initial 50-prompt dataset | Created; machine-generated; linguistic review pending |
| Dataset validator | Structural validation implemented; linguistic correctness not verified |
| Automated tests | 194 passing tests at the pilot checkpoint |
| Gemini integration | Implemented |
| Ollama integration | Implemented |
| Experiment runner | Implemented |
| Results inspector | Implemented |
| Smoke test | Completed |
| Resume mechanism | Recorded requests skipped, including failures; covered by automated tests |
| Full pilot experiment | Completed; 100 recorded responses |
| Quality evaluation | Planned |
| Rule-based router | Implemented and evaluated offline |
| Token analysis | Preliminary analysis completed |
| ML-based intelligent router | Planned |
| Script rewriting | Planned |
| Router auditor | Planned |
| Model usage monitoring | Planned |
| Quota-aware routing | Optional enhancement |

## Repository Structure

```text
open-source-meta-router/
|-- configs/
|   `-- models.yaml
|-- data/
|   |-- prompts/
|   |   `-- pilot.jsonl
|   |-- analysis/
|   |   `-- pilot_run_001_v3/
|   |-- outputs/
|   |-- scores/
|   `-- README.md
|-- docs/
|   |-- architecture.md
|   |-- pilot_findings.md
|   |-- verification_log.md
|   `-- schema.md
|-- notebooks/
|-- runs/
|-- scripts/
|   `-- verify_project.py
|-- src/
|   |-- validate_data.py
|   |-- run_sweep.py
|   |-- inspect_run.py
|   |-- router_proto.py
|   `-- analyze_tokens.py
|-- tests/
|   |-- test_validate_data.py
|   |-- test_run_sweep.py
|   |-- test_inspect_run.py
|   |-- test_router_proto.py
|   `-- test_analyze_tokens.py
|-- .env.example
|-- .gitignore
|-- .python-version
|-- requirements.txt
|-- requirements-pilot.txt
|-- requirements-analysis.txt
|-- requirements-router.txt
|-- requirements-providers.txt
|-- CONTRIBUTING.md
|-- DATA_LICENSE
|-- LICENSE
`-- README.md
```

## Installation and Setup

### Prerequisites

- Git
- uv package manager
- Python 3.12.16
- Ollama
- Gemini API key

The current development environment uses Windows, PyCharm, Command Prompt (CMD), and uv. PowerShell instructions are also provided.

### Step 1 — Clone the Repository

```powershell
git clone https://github.com/narnelikhith/open-source-meta-router.git
cd open-source-meta-router
```

### Step 2 — Create the Python Environment

```powershell
uv python install 3.12.16
uv venv --python 3.12.16 .venv
.\.venv\Scripts\Activate.ps1
```

For Windows Command Prompt (CMD), activate the same environment using:

```cmd
.venv\Scripts\activate.bat
```

If the existing project environment is already configured, do not recreate it.

### Step 3 — Install Dependencies

Install the pinned pilot environment:

```powershell
uv pip install -r requirements-pilot.txt
```

Verify dependency compatibility:

```powershell
uv pip check
```

The pinned dependency file contains the versions recorded from the working pilot environment. An independent fresh-install reproduction test is pending.

For flexible development installations, use `requirements.txt` instead.

### Step 4 — Configure API Credentials

For a fresh setup only, create a local environment file:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

For Windows Command Prompt (CMD):

```cmd
if not exist .env copy .env.example .env
notepad .env
```

Configure the Gemini API key:

```text
GEMINI_API_KEY=your_api_key_here
```

Do not overwrite an existing `.env` file containing valid credentials.

Never commit `.env`, API keys, or private credentials.

### Step 5 — Configure Ollama

Ensure Ollama is installed and running.

Download the local model:

```powershell
ollama pull qwen3:8b
```

Verify the downloaded model:

```powershell
ollama list
```

## Dependency Files

| File | Purpose |
|---|---|
| requirements.txt | Core development dependencies |
| requirements-pilot.txt | Pinned pilot environment |
| requirements-analysis.txt | Statistical analysis and visualization |
| requirements-router.txt | Embeddings and script rewriting |
| requirements-providers.txt | Additional API providers |

Optional dependency files are intended for later development stages and are not required for the current pilot.

## Dataset Validation

Validate the complete pilot dataset:

```powershell
python src/validate_data.py data/prompts/pilot.jsonl --full-matrix
```

Expected result: 50 valid records.

Run automated tests:

```powershell
python -m pytest -q
```

The automated test suite covers dataset validation, experiment execution, recovery, run locking, result inspection, offline routing and token analysis. Run the full suite to verify the current test count.

Automated validation checks structural correctness. It does not establish linguistic or semantic correctness.

## Running Experiments

### Smoke Test

Evaluate two prompts using the two enabled models:

```powershell
python src/run_sweep.py --limit 2 --run-id smoke_001
```

Inspect the results:

```powershell
python src/inspect_run.py --run-id smoke_001
```

Expected request count: four.

Use a new run ID when starting a new experiment.

### Full Pilot Experiment

```powershell
python src/run_sweep.py --run-id pilot_run_001
```

The current configuration contains 50 prompts and two enabled models, resulting in 100 planned requests.

Inspect the completed experiment:

```powershell
python src/inspect_run.py --run-id pilot_run_001
```

Keep the laptop connected to power and prevent it from entering sleep mode during local inference.

### Resume an Interrupted Experiment

Run the original command again using the same run ID and unchanged experiment settings.

```powershell
python src/run_sweep.py --run-id pilot_run_001
```

Previously recorded requests are skipped, including recorded failures.

### Retry Failed Requests

Failed requests can be retried in a separate recovery run:

```powershell
python src/run_sweep.py --run-id pilot_retry_001 --retry-failed-from pilot_run_001
```

Original experimental records are preserved.

Failed-request recovery is covered by mocked automated tests. Live end-to-end recovery verification remains pending.

## Preliminary Pilot Findings

The pilot recorded 100 technically successful responses across 50 prompts and two models, including eight truncated Qwen3 responses. See [pilot findings](docs/pilot_findings.md) for measurements and limitations.

Corrected analysis reports are available in data/analysis/pilot_run_001_v3/. Raw response logs are retained locally and are not included in this checkpoint. Exact offline reproduction requires the original logs.

## Experimental Data Integrity

- All dataset and result files use UTF-8 JSONL.
- Results are stored in `data/outputs/<run_id>.jsonl`.
- Each result has a unique run, prompt, model, and repeat identifier.
- Duplicate result keys are rejected.
- Per-run file locking prevents concurrent access by cooperating runner and inspector processes using the same run path.
- Interrupted writes with a malformed unterminated final record can be recovered after preserving the damaged tail in a separate backup.
- Corruption in earlier records or complete malformed records is rejected.
- Recovery source files are read without modification.
- Recovery does not guarantee protection against every power-loss or storage-failure scenario.
- Raw model responses are preserved without modification.
- Failed and truncated responses remain part of the experimental record.
- Technically successful responses with finish reasons length, max_tokens, or max_output_tokens are counted as truncated.
- Technical success does not establish response quality.

## Cost and Latency Limitations

Gemini cost is currently recorded as `null` because automated pricing calculation is not implemented.

Local Ollama inference records zero direct API cost. This excludes hardware, electricity, and other computational expenses.

Recorded latency represents the final request attempt and excludes earlier attempts and retry delays.

Local and cloud latency measurements must be interpreted under their respective execution conditions.

Time-to-first-token measurement is not implemented yet.

## Windows UTF-8 Support

For Windows PowerShell, explicitly specify UTF-8 when reading multilingual JSONL files:

```powershell
Get-Content -Encoding UTF8 data/outputs/smoke_001.jsonl
```

Python scripts should explicitly use UTF-8 when reading and writing experimental data.

Python UTF-8 mode can also be enabled for the current Windows user:

```powershell
[Environment]::SetEnvironmentVariable("PYTHONUTF8", "1", "User")
```

Restart the terminal environment before verifying the new setting.

Incorrect terminal encoding can cause multilingual text to appear garbled even when the underlying files are correctly encoded.

## Evaluation Metrics

| Metric | Definition |
|---|---|
| Technical success rate | Proportion of requests completed without recorded errors and with non-empty responses |
| Truncation rate | Proportion of technically successful responses identified as truncated |
| Quality | Automated or human evaluation score |
| Language fidelity | Correctness of the requested language and script |
| Token usage | Available reported input and output token counts; excludes unreported usage |
| Direct API cost | Known recorded API costs; unknown costs are not treated as zero |
| Latency | Final-attempt request duration, excluding earlier attempts and retry delays |
| Quality retained | Router quality relative to the best single-model baseline |
| Cost saved | Cost reduction relative to the selected baseline |
| Oracle gap | Difference between router performance and oracle performance |

Quality-related metrics and learned-router optimization remain planned. Technical success, truncation, latency, token consumption and offline replay metrics are implemented.

## Development Roadmap

- [x] Repository structure
- [x] Dataset and results schema
- [x] Initial 50-prompt pilot dataset
- [x] Dataset validator
- [x] Automated dataset validation tests
- [x] Gemini integration
- [x] Ollama integration
- [x] Experiment runner
- [x] Results inspector
- [x] Smoke-test execution
- [x] Resume mechanism for recorded requests, including failures
- [ ] Independent environment reproduction test
- [x] Failed-request recovery with mocked automated tests
- [x] Per-run locking and concurrent-write protection
- [x] Interrupted-write recovery and damaged-tail backup
- [ ] Live failed-request recovery verification
- [x] Architecture documentation
- [ ] Native-speaker dataset review
- [x] Full pilot experiment
- [x] Offline rule-based router prototype and replay evaluation
- [x] Result record validation in the inspector
- [ ] Quality score validation
- [ ] Evaluation rubric
- [ ] Automated LLM judge
- [ ] Human quality evaluation
- [x] Preliminary token consumption analysis
- [ ] Full monetary cost analysis
- [ ] Language and script detection
- [ ] Multilingual embeddings
- [ ] Quality prediction model
- [ ] Intelligent model routing
- [ ] Route-and-rewrite mechanism
- [ ] Router auditor
- [ ] Model usage tracking and aggregation
- [ ] Per-model usage meters and request history
- [ ] Optional configured usage limits and quota-aware routing
- [ ] Full benchmark dataset
- [ ] Optional demonstration interface, subject to time availability
- [ ] Final research evaluation

## Research Limitations

- The current pilot is small and machine-generated.
- The pilot contains only five underlying intents, limiting statistical conclusions and machine-learning generalization.
- Development targets zero additional expenditure using free-tier APIs and existing local hardware.
- Cloud API availability, rate limits and free-tier quotas may restrict benchmark size.
- Local inference performance depends on available hardware and model configuration.
- Unknown API costs must not be interpreted as zero cost.
- Reported latency excludes earlier attempts and retry delays.
- The revised benchmark targets are provisional and subject to faculty approval.
- Research novelty requires further literature comparison and experimental validation.
- Native-speaker review is required before making formal multilingual quality claims.
- Pilot results are intended for pipeline development and preliminary observations.
- In the pilot translation intent, the English control translates into Hindi, while the Indic prompts translate into English. The English control is therefore excluded from paired comparisons for this intent.
- Final conclusions require larger datasets, controlled comparisons, and appropriate statistical evaluation.

## Research Foundation

### Provisional Base Paper

Haiteng Wang, Lei Ren, Tuo Zhao, and Lu Jiao, CoLLM: Industrial Large-Small Model Collaboration With Fuzzy Decision-Making Agent and Self-Reflection, IEEE Transactions on Fuzzy Systems, 2026. DOI: 10.1109/TFUZZ.2025.3594229.

The paper provides a conceptual foundation for dynamic model selection and computational efficiency. Its industrial prediction architecture differs from our multilingual text-routing framework.

### Supporting Research

- Toward Energy-Aware LLM Inference for Text2SQL Workflows Through Context-Driven Model Routing. DOI: 10.1109/ACCESS.2026.3709895.
- RouteLLM: Learning to Route LLMs with Preference Data.
- FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance.

Base paper selection remains subject to faculty approval. Research novelty has not yet been established through comprehensive literature comparison and experimental evaluation.

## Documentation

- [Dataset and Results Schema](docs/schema.md)
- [Project Verification Log](docs/verification_log.md)
- [System Architecture](docs/architecture.md)
- [Pilot Experiment and Preliminary Research Findings](docs/pilot_findings.md)
- [Dataset License](DATA_LICENSE)
- [Project License](LICENSE)

Additional architecture and evaluation documentation will be added as development progresses.

## License

Refer to `LICENSE` for the source code license and `DATA_LICENSE` for dataset licensing information.