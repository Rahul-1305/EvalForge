![EvalForge cover](evalforge-cover.png)

# EvalForge 2.0 — LLM evaluation and regression platform

**LLMOps · AI reliability · Model evaluation · Regression testing · CI/CD**

EvalForge measures whether a candidate language-model output satisfies explicit quality rubrics before a release. Run a benchmark, inspect per-case results, compare paired runs on an identical fingerprinted dataset, and enforce a configurable quality gate. It supports **actual Ollama inference**, user-supplied outputs from any model, and an offline extractive baseline.

[Project overview (PDF)](EvalForge_Project_Overview.pdf) · [Architecture](ARCHITECTURE.md) · [Demo](DEMO.md) · [Validation](VALIDATION.md) · [Interview guide](INTERVIEW_GUIDE.md)

## What it does

- **Benchmark:** 30 transparent synthetic fixtures across grounding, abstention, prompt-injection canaries, structured JSON, and numerical reasoning.
- **Evaluation:** normalized required/forbidden phrase checks, citation-ID checks, exact abstention and strict JSON value/type validation. No hidden LLM judge.
- **Regression:** stable suite/scorer hash, case-aligned changes, category deltas, and exploratory exact paired test.
- **Release gates:** overall and per-category pass rates, critical failures, provider errors, paired regressions, optional real-model p95 latency.
- **Observability:** background evaluation progress, SQLite run persistence, case evidence/output/checks, actual Ollama token counts when reported, CSV/JSON export.
- **Automation:** CLI with meaningful exit codes, GitHub Actions, Docker configuration and local launch script.

## Quick start (Windows / Python 3.12)

Extract the GitHub ZIP. Double-click `Start_EvalForge.bat`, or run:

```powershell
py -3.12 start.py
```

Open **http://127.0.0.1:8003**. The launcher creates an isolated virtual environment and installs the pinned requirements.

Manual setup:

```bash
git clone https://github.com/Rahul-1305/EvalForge.git
cd EvalForge
python -m venv .venv
# Activate .venv using your shell's command.
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8003
```

## Two-minute demo

1. Run **Reference fixture · supplied**. The authored reference outputs should pass 30/30.
2. Run **Degraded fixture · supplied**. Deliberately modified outputs should pass 24/30, with six regressions and a failed release gate.
3. Compare the first run with the second. Inspect category deltas and the failed cases.
4. Expand a case (e.g., unsupported citation, canary leak, wrong JSON type or wrong calculation), and export the report as CSV or JSON.
5. Run the extractive baseline and compare. It simply echoes provided context and intentionally will not solve every question.

These supplied fixtures are exact bundled strings, **not generated LLM predictions**. A 30/30 reference result confirms rubric plumbing, not real model accuracy. The deliberately degraded fixture shows the release gate detects known errors.

## Evaluate your own outputs

Select **Custom supplied outputs**. Paste a JSON object mapping every bundled case ID to the answer from your application, or supply a custom JSON array using the schema in `schema.py` and `demo-suite.json`. All IDs must match exactly. The evaluator does not silently synthesize or alter supplied output strings.

```bash
python quality_gate.py --mode supplied --outputs my-predictions.json --report candidate.json
python quality_gate.py --mode supplied --suite my-suite.json --outputs my-predictions.json
```

## Optional real model inference

Install Ollama separately and run:

```bash
ollama pull qwen2.5:3b
ollama serve
```

If Ollama is already running, do not start a second server. Set `OLLAMA_MODEL` or `OLLAMA_URL` in your shell if needed. Select **Ollama model** and start a run; this can take several minutes. Only actual Ollama requests receive measured model-inference latency and reported token counts. Model errors fail cases; after three consecutive provider failures remaining cases are marked skipped/failed. No automatic fallback. Real Ollama inference was not available in the development environment; the provider contract was tested using a deterministic test double.

## CLI and release gate

```bash
python quality_gate.py --preset reference --report reference-report.json
python quality_gate.py --preset regression --baseline reference-report.json --report regression-report.json
```

The first command exits 0; the deliberately degraded fixture exits 1. Invalid inputs/runtime errors exit 2. For actual model inference, use `--mode ollama`. Configure thresholds using `--min-pass-rate`, `--min-category-rate`, `--max-regressions`, `--max-critical-failures`, `--max-errors`, and `--max-p95-ms` (Ollama only). Rates use decimals from 0 through 1.

## Architecture

```text
Dataset + explicit case rubrics    Candidate outputs / Ollama
                 \\                 /
                  Evaluation engine
                       |
              Per-case checks + traces
                       |
           Aggregation + quality policy
                       |
          SQLite history + paired comparison
                       |
           Dashboard / CSV / JSON / CI CLI
```

| API endpoint | Responsibility |
|---|---|
| GET /api/health | Version and authentication mode |
| GET /api/cases | Bundled cases and suite fingerprint |
| POST /api/runs | Queue evaluation (HTTP 202) |
| GET /api/runs | Recent run summaries |
| GET /api/runs/{id} | Progress and completed report |
| GET /api/compare?baseline=...&candidate=... | Same-suite paired comparison |
| GET /api/runs/{id}/csv or /json | Export completed report |

## Validation

```bash
python -m unittest discover -v
python smoke.py
node --check dashboard.js
```

- **45/45 automated tests passed** locally.
- Reference fixtures: **30/30 PASS**. Deliberately degraded fixtures: **24/30, six regressions, FAIL**.
- Live HTTP smoke: dashboard, background jobs, comparison and export passed.
- CI workflow reproduces both passing and deliberately failing quality gates. See [VALIDATION.md](VALIDATION.md).

Docker: `docker compose up --build` binds localhost port 8003. Docker execution and browser end-to-end, live Ollama inference, and real-world quality are not verified. No production deployment or independent validation is claimed.

## Scope and privacy

Default local workspace has no auth; optionally export a shared ASCII bearer token (16+ characters) via `EVAL_TOKEN` and enter it in the UI. This is not a production identity system. Keep the server on localhost; only use permitted datasets. An operator-configured Ollama endpoint receives the question/context. Rubrics test narrow measurable conditions, not entailment, full factual correctness, or robust jailbreak resistance. No software license has been selected.
