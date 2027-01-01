# Gnani Evon v3.5 provider

## Scope

Gnani is an additional candidate for BM01, not a production routing
recommendation. The owner demonstrated live API connectivity with the
OpenAI-compatible protocol and the explicit `X-API-Key-ID` header.
Two short greeting calls returned 128 input tokens and 178 / 469 output
tokens respectively. Those requests were not controlled benchmark
measurements, and they do not establish efficiency, quality or cost.

This adapter uses the existing HTTP client and sweep result schema.
No new dependency is required. Existing provider adapters, default model
configuration, datasets and historical run hashes are unchanged. The
shared validator subprocess invokes its module from the repository root
so an ordinary terminal does not need PyCharm-specific import paths.

## Secure configuration

The only supported destination is the verified HTTPS base
`https://api.vachana.ai/v1`. The key is read from `GNANI_API_KEY`
and sent only in the required authentication header. Redirects are
disabled. The runner gives the session environment value precedence over
an older local .env value for this provider. Never share or commit keys.
If exposed, revoke and replace the key in the provider dashboard.
Only the empty placeholder belongs in the tracked .env.example.

The API model identifier is `evon-v3.5`; the returned model identifier is
logged when supplied, but this does not establish an immutable model
snapshot. The reasoning mode is explicit and part of the settings hash.

Sources consulted:
- https://docs.gnani.ai/api/introduction/introduction
- https://docs.gnani.ai/api/LLM/thinking
- https://docs.gnani.ai/python-sdk/llm

## Controlled pilot

The separate configuration `configs/gnani_pilot.yaml` is not the default
sweep. It selects one profile with thinking disabled, 256 maximum output
tokens, temperature 0, a 60-second request timeout and zero automatic retries.
The request cap is ten planned logical requests per profile per run ID,
including already completed requests. It is not a provider-enforced
credit or dollar cap and does not prevent repeated new run IDs or charges
for calls that fail or time out. Re-running the same successful run ID
skips recorded results; use a new run ID only for a deliberately new
experiment. Failed requests stay recorded. On authentication, payment,
permission, or rate-limit errors the runner stops after logging the error.

After the owner checks the dashboard balance, explicitly authorizes the
credit expenditure, and sets the key privately, run from the Windows
project terminal:

```cmd
python -m src.run_sweep --config configs/gnani_pilot.yaml --run-id gnani_pilot_001 --limit 10 --allow-gnani
python src/inspect_run.py --run-id gnani_pilot_001
```

The first ten records of the existing pilot are the ten forms of INT001
(an easy training-split chat intent). All four languages are represented,
but not all tasks or difficulties. This is an integration smoke test, not
a representative quality study. Do not claim comparable benchmark results
from this alone. Do not submit the 1500-prompt candidate to the provider
before dataset gates and expenditure approval. Capture the balance before
and after under the same account with no other requests, together with the
actual run output, when investigating credits. Keep raw outputs local
under the ignored data/outputs directory.

## Accounting and failure semantics

- Logs retain provider-reported prompt and completion tokens. Completion
  totals already include thinking when enabled; do not add reasoning
  tokens again. Only the answer is retained, not separate thinking text.
- Missing token usage is represented as null rather than estimated.
- Existing runner latency measures the recorded HTTP attempt end-to-end;
  time to first token is unknown for this non-streaming adapter.
- Cost remains null: credits are not an established USD conversion.
  No zero-cost assumption or fabricated price. Confirm the account's
  pricing and credit accounting before cost-aware comparisons.
- Supported reasoning values: none, minimal, low, medium and high.
  Use distinct profile names/configs and run IDs for different reasoning
  settings. The first pilot uses none; there is no automatic thinking
  selection or cross-provider fallback inside a benchmark measurement.
  A later serving router can implement fallback explicitly, preserving
  model attribution and measuring its additional time and costs.
- Transport and HTTP failures are recorded with error codes, not response
  headers or credential contents. A successful but empty answer is a
  failure, including when the output budget is exhausted.

## Validation

The tests mock the HTTP transport; they do not consume credits. They cover
the official endpoint and authentication, explicit reasoning settings,
token accounting, timeout, HTTP errors, unknown costs, preflight guards,
resume safety, failure stopping and unchanged historical setting hashes.
The owner's earlier manual calls verify connectivity, not execution through
this new adapter. The subsequent owner-run live smoke test is documented
in [Gnani pilot results](gnani_pilot_results.md): ten of ten requests
succeeded, on one easy training chat intent. The corrected dataset
semantic audit, leakage adjudication, scoring protocol and final model
roster remain open.
