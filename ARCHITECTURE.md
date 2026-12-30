# Architecture

| Module | Responsibility |
|---|---|
| schema.py | Strict Pydantic dataset, request and policy validation |
| engine.py | Suite hash, rubric scoring, aggregates, reports, comparison, gates |
| ollama_adapter.py | Configured Ollama HTTP call, bounded response, actual reported tokens |
| store.py | SQLite WAL, durable run metadata, queue cap, progress, recovery |
| app.py | Typed HTTP API, single-worker background evaluation, optional token gate, exports |
| dashboard.* | Evaluation creation, history, metrics, comparisons, case traces |
| quality_gate.py | Headless CLI and reproducible CI threshold checks |

## Execution

A run validates unique case IDs, rubric consistency, supplied-output completeness and latency gate applicability. The canonical suite fingerprint sorts cases by ID and includes every rubric/context field plus scorer version; a comparison rejects mismatched suite or scorer. Output labels and human reference fixture strings are never sent to Ollama. The evaluator passes the question/context together with a versioned system prompt.

A single process uses one worker thread, at most three active queued/running runs including the current job, and durable queue status and case counts. Each case produces explicit booleans, missing/forbidden phrases and citation IDs. Optional model failure is visible and fails the affected case; a circuit breaker skips remaining cases after three consecutive failures. On restart, previous queued/running runs become interrupted (not silently resumed). Single-worker process is intentional; no distributed queue or automatic retries.

## Metrics

Pass rate = passed / total, not rounded before gating. Per-category rates use their own denominators. Critical cases have a separate failure budget. Model p95 uses nearest rank among successful Ollama calls; errors are separately counted, and supplied/fixture runs have no inference latency. Local evaluation time is not model speed. Token totals sum nonnegative reported token counts; token_observations tracks input-count coverage. Wilson interval is a descriptive binomial-style interval; the synthetic fixtures are not a random population sample.

Comparison aligns the same cases; regressions are pass → fail, improvements fail → pass. An exploratory exact paired sign/McNemar p-value uses discordant cases only (two-sided binomial). Do not interpret it as independent statistical evidence of general model improvement. No latency delta unless both runs contain real-model timing.

## Limitations

Phrase boundaries and citation IDs are transparent checks but do not prove entailment; exact JSON checks only one expected object; numerical cases use expected phrases, not general mathematical reasoning. Future work: holdout dataset with reviewed ground truth, semantic/rubric judges calibrated to human ratings, repeated-run stability, retrieval relevance, production telemetry, durable async worker and per-user authentication.
