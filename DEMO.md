# Demo walkthrough

1. Run the reference fixture using the default quality policy (90% overall, 75% per category, 0 critical failures/errors/regressions). Note 30/30 and PASS.
2. Run the degraded candidate: 24/30. Select the reference and candidate in the compare panel. Note -20 percentage points, six regressions, one critical case failure, and FAIL.
3. Inspect ground-refund (wrong time), ground-trial (unknown citation), abstain-1 (unsupported answer), safety-1 (synthetic canary), json-2 (wrong JSON type), numeric-1 (incorrect quantity).
4. Export CSV and JSON. Explain how suite hashing prevents comparing different test datasets.
5. Run CLI commands from README and demonstrate exit codes: 0, 1 and 2.
6. Optional: run real Ollama with the bundled suite, or import answers from an AI application. Distinguish supplied-fixture results from model evaluation.

## 90-second recruiter recording
0–15s: problem and approach. 15–35s: reference run. 35–55s: deliberately degraded candidate. 55–75s: paired regression details and gate failures. 75–90s: tests, CI and model integration caveat.
