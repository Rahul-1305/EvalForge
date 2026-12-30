# Validation report

The release was tested locally in Python 3.12 with FastAPI, SQLite and Node.

| Check | Result | Scope |
|---|---|---|
| Unittest suite | 45/45 passed | Rubric scoring, citations, exact JSON, suite hash, provider contracts, comparison, policy, queue bound, API, auth and CSV |
| Reference fixture | 30/30 PASS | Authored outputs; verifies evaluation plumbing |
| Degraded fixture | 24/30 FAIL | Six intentional case regressions, -20 pp, one critical case failure |
| Live HTTP smoke | PASS | Uvicorn, dashboard HTML, queued runs, compare and CSV |
| Node JS syntax | PASS | Syntax, not browser E2E |
| CLI gate | PASS | Reference exits 0, deliberate regression exits 1; invalid input exits 2 |
| Model inference | Not run | Ollama contract tested using a deterministic double; no real-model quality claim |
| Docker/browser visual E2E | Not run | Files supplied; verify locally |
| GitHub Actions | Workflow supplied | Check live Actions status |

Reports `reference-report.json` and `regression-report.json` contain the exact local output. The bundled cases are synthetic, hand-authored and in-sample. Results cannot be treated as estimates of real-world LLM accuracy. Rerun `python -m unittest discover -v`, `python smoke.py`, and the two CLI commands in README.
