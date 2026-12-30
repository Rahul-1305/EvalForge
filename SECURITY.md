# Security and privacy

This is a local portfolio evaluation workspace. Default no-auth mode must bind localhost. Optional `EVAL_TOKEN` is a shared bearer secret, not per-user auth. Avoid sending real secrets/private datasets. The browser keeps the token in its current input, not local storage. No real API keys are included; the prompt-injection canary is synthetic and public by design.

Controls: strict bounded data models, exact supplied-output mapping, 40-second provider HTTP timeout and bounded response, explicit failure/skip status, single worker and three-active-job cap, restrictive main-console CSP, untrusted strings rendered as text, spreadsheet formula prefix escaping, restrictive loopback launcher and Docker binding. Model endpoint is configured by the server operator; no user-specified endpoint in API. A configured external endpoint receives question/context.

Limitations: no TLS termination, per-user authorization, production rate limiting, distributed worker or independent adversarial evaluation; SQLite contains plaintext prompts and outputs. Local operators with filesystem access can modify data. The evaluator checks specific canaries/citations/rubrics and does not guarantee comprehensive safety. Do not publicly post private data or secrets in issues.
