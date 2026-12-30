# Interview guide

**30-second explanation:** EvalForge is a repeatable LLM evaluation and regression platform. It scores model outputs against explicit groundedness, abstention, safety-canary, JSON and numerical expectations. A suite fingerprint ensures paired comparisons use identical rubric cases; configurable quality gates block a candidate with critical failures or regressions. It also supports real local Ollama calls and imported model outputs.

| Question | Answer |
|---|---|
| Why use deterministic scoring? | Transparent, inexpensive and repeatable checks; limitations include semantic paraphrases and incomplete entailment. |
| Why a suite fingerprint? | A rate change is not meaningful when case/rubric definitions changed. Hash includes scorer version. |
| Why paired comparisons? | Each candidate is compared against the same case; distinguish regressions/improvements rather than only aggregate deltas. |
| What is p95? | Nearest-rank latency such that roughly 95% of observed successful calls are at or below it. Imported outputs have no model timing. |
| Why critical checks? | A high aggregate rate can hide a serious failure; explicit critical/error budgets prevent that. |
| What if Ollama is down? | Failed cases are recorded, circuit breaker stops after three consecutive failures, and gates fail under default policy. |
| How trustworthy are 30/30 results? | These are authored reference fixtures, not actual model quality. Use independently reviewed holdout cases and real predictions. |
| Why strict JSON validation? | Wrong value types, duplicate/extra keys and invalid JSON can cause downstream automation failures even if response looks plausible. |
| What would you improve? | Human-calibrated semantic evaluation, repeated model inference, holdout samples, production telemetry and secure multi-user infrastructure. |

**Resume draft after running and understanding:** Developed an LLMOps evaluation platform with rubric-driven scoring, scorer-aware dataset fingerprinting, paired regression analysis, critical/per-category quality gates, background jobs and CI automation; verified with 45 automated tests and a 30-case synthetic benchmark.
