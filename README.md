# Open-Source Meta Router for LLMs

A routing framework and benchmark for Telugu, Tamil, Hindi, and English prompts. It tests whether a learned router can beat the best single model on quality per dollar, and by how much. It also tests whether rewriting a prompt between Romanized and native script before sending it improves quality or cuts tokens.

The repo also includes a **router auditor**. It replays your own request logs against candidate models and reports whether routing is worth it for your traffic.

> **Status:** Research and development in progress. Nothing below is final until the roadmap items are checked off.

## Research Questions

1. Does a learned router beat the best single model on Indic prompts, and by how much?
2. How many more tokens does each model use for native script, Romanized, and code-mixed text than for English?
3. Can converting between Romanized and native script before sending a prompt raise quality or reduce cost? Can a router learn when to do it?
4. How far can an LLM judge be trusted on Telugu, Tamil, and Hindi, compared with human review?

## Components

### 1. Dataset
- About 1,500 prompts in Telugu, Tamil, and Hindi, with English as a control.
- Three input forms per language: native script, Romanized, and code-mixed.
- Five task types: casual conversation, factual questions, summarization, translation, and reasoning.
- Prompts are built as matched sets: one intent rendered in every language and form, so comparisons are paired.

### 2. Model Sweep
- Every prompt runs through 5–7 models: one frontier model, two low-cost API models, one Indic-focused model, and one or two small local models run with Ollama.
- Logged per answer: input and output tokens, cost, latency, finish reason, and raw output.
- Quality is scored by an LLM judge. About 10% of scores are checked by hand, with extra sampling for Telugu and Tamil, to measure how far the judge can be trusted.

### 3. Token-Cost Study
- Tokens per character and per word for each model, language, and script, reported as a ratio to English.
- Cost per 1,000 prompts in each form.

### 4. Router
- Language and script detection (IndicLID or fastText).
- Multilingual prompt embeddings.
- A small classifier that predicts each model's quality for a prompt.
- A single setting that trades quality against cost.
- **Route and rewrite:** transliteration between Romanized and native script is an extra routing choice the router can learn.

### 5. Router Auditor
- Input: your request logs and a list of candidate models.
- It replays a sample of requests and reports whether routing beats your best single model, with bootstrap confidence intervals.
- It compares against these baselines: best single model, cheapest adequate model, rule-based routing, and an oracle.

## Evaluation Metrics

| Metric | Definition |
|---|---|
| Quality | Judge score (0–1), checked against human scores |
| Cost | USD per 1,000 prompts, from a dated price table |
| Latency | Time to first token and total time, reported separately for API and local models |
| Token usage | Input and output tokens per model, language, and script |
| Quality retained | Router quality divided by best-single-model quality |
| Cost saved | Cost reduction versus always using the best single model |
| Oracle gap | Distance between the router and a perfect per-prompt choice |

## Repository Structure
