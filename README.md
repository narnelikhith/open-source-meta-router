# Open-Source Meta Router for LLMs

An open-source multilingual LLM routing framework and benchmark focused on Telugu, Tamil, Hindi, and English.

The project investigates whether intelligent model selection can improve response quality, reduce inference costs, and optimize latency. It also explores whether rewriting prompts between Romanized and native scripts can improve model performance or reduce token consumption.

> **Status:** Active research and development. The dataset validation and experimental pipeline are operational. Intelligent routing, quality scoring, script rewriting, and the router auditor are planned components.

## Research Questions

1. Can a learned router outperform the best single-model baseline on multilingual prompts?
2. How does token consumption vary across languages and input forms?
3. Can converting between Romanized and native scripts improve quality or reduce cost?
4. How reliable are automated LLM judges compared with native-speaker evaluations?
5. Can intelligent routing retain response quality while reducing inference costs?

## Project Components

### 1. Multilingual Dataset

- Target dataset size: approximately 1,500 prompts.
- Languages: Telugu, Tamil, Hindi, and English.
- Input forms: native script, Romanized, code-mixed, and English control.
- Task categories: conversation, factual questions, summarization, translation, and reasoning.
- Difficulty levels: easy, medium, and hard.
- Matched intents enable paired comparisons across languages and forms.

The current pilot contains 50 machine-generated prompts across five intents. Native-speaker verification is pending.

### 2. Model Sweep

The planned benchmark evaluates 5–7 language models.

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

### 4. Token-Cost Study — Planned

- Token consumption by model, language, and input form.
- Tokens per character and word.
- Token usage relative to matched English prompts.
- Direct API cost per 1,000 prompts when pricing information is available.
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

## Current Status

| Component | Status |
|---|---|
| Repository structure | Completed |
| Dataset and results schema | Completed |
| Initial 50-prompt dataset | Completed; native-speaker review pending |
| Dataset validator | Implemented |
| Automated dataset validation tests | 11 tests passed |
| Gemini integration | Implemented |
| Ollama integration | Implemented |
| Experiment runner | Implemented |
| Results inspector | Implemented |
| Smoke test | Completed |
| Resume mechanism | Verified for successful requests |
| Full pilot experiment | Pending |
| Quality evaluation | Planned |
| Intelligent router | Planned |
| Script rewriting | Planned |
| Router auditor | Planned |

## Repository Structure

```text
open-source-meta-router/
├── configs/
│   └── models.yaml
├── data/
│   ├── prompts/
│   │   └── pilot.jsonl
│   ├── outputs/
│   └── scores/
├── docs/
│   └── schema.md
├── notebooks/
├── runs/
├── src/
│   ├── validate_data.py
│   ├── run_sweep.py
│   └── inspect_run.py
├── tests/
│   └── test_validate_data.py
├── .env.example
├── .gitignore
├── .python-version
├── requirements.txt
├── requirements-pilot.txt
├── requirements-analysis.txt
├── requirements-router.txt
├── requirements-providers.txt
├── DATA_LICENSE
├── LICENSE
└── README.md
```

## Installation and Setup

### Prerequisites

- Git
- uv package manager
- Python 3.12.16
- Ollama
- Gemini API key

The current development environment uses Windows and PowerShell.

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
Copy-Item .env.example .env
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

The current dataset validator test suite contains 11 passing tests.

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

The failed-request recovery mechanism is implemented but has not yet been tested end to end during environment recovery.

## Experimental Data Integrity

- All dataset and result files use UTF-8 JSONL.
- Results are stored in `data/outputs/<run_id>.jsonl`.
- Each result has a unique run, prompt, model, and repeat identifier.
- Duplicate result keys are rejected.
- Raw model responses are preserved without modification.
- Failed and truncated responses remain part of the experimental record.
- Truncation is identified using `finish_reason = length`.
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
| Truncation rate | Proportion of responses identified as truncated |
| Quality | Automated or human evaluation score |
| Language fidelity | Correctness of the requested language and script |
| Token usage | Reported input and output token counts |
| Direct API cost | Recorded monetary API charges |
| Latency | Recorded request duration |
| Quality retained | Router quality relative to the best single-model baseline |
| Cost saved | Cost reduction relative to the selected baseline |
| Oracle gap | Difference between router performance and oracle performance |

Quality-related and routing-related metrics are planned and are not yet implemented.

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
- [x] Resume mechanism for successful requests
- [ ] Independent environment reproduction test
- [ ] Failed-request recovery verification
- [x] Architecture documentation
- [ ] Native-speaker dataset review
- [ ] Full pilot experiment
- [ ] Model results and quality score validators
- [ ] Evaluation rubric
- [ ] Automated LLM judge
- [ ] Human quality evaluation
- [ ] Token-cost analysis
- [ ] Language and script detection
- [ ] Multilingual embeddings
- [ ] Quality prediction model
- [ ] Intelligent model routing
- [ ] Route-and-rewrite mechanism
- [ ] Router auditor
- [ ] Full benchmark dataset
- [ ] User interface
- [ ] Final research evaluation

## Research Limitations

- The current pilot is small and machine-generated.
- Native-speaker review is required before making formal multilingual quality claims.
- Pilot results are intended for pipeline development and preliminary observations.
- In the pilot translation intent, the English control translates into Hindi, while the Indic prompts translate into English. The English control is therefore excluded from paired comparisons for this intent.
- Final conclusions require larger datasets, controlled comparisons, and appropriate statistical evaluation.

## Documentation

- [Dataset and Results Schema](docs/schema.md)
- [System Architecture](docs/architecture.md)
- [Dataset License](DATA_LICENSE)
- [Project License](LICENSE)

Additional architecture and evaluation documentation will be added as development progresses.

## License

Refer to `LICENSE` for the source code license and `DATA_LICENSE` for dataset licensing information.