# Implementation order and acceptance gates

P0: Validate existing adaptive harness on a disposable project. Confirm actual host/model support, no config overwrite, subscription isolation. Integrate durable queue with an authorized execution adapter only after stale-worker fencing, idempotent effects, cancellation, retry budgets and heartbeat tests. Never execute arbitrary task payloads as shell commands.

P1: Establish versioned event schemas and deterministic save/replay. Anomaly consumes observation events, not hidden state; evolution consumes measured outcomes and requires human-approved capability/security changes. Social simulation uses stable synthetic identities and deterministic clocks. ONEIRIC runs isolated copies and returns typed, validated proposals; no untrusted generated code. Build a synthetic three-resident demo and prove a complete observation → hypothesis → dream → approved change → replay loop.

P2: Optimizer consumes real profiler traces; no synthetic FPS claims. Compare baseline and candidate using fixed routes and hardware. Cinematics chooses safe presentation cues without changing narrative state. Origin exports sanitized approved attribution snapshots with license checks. QA gates release on actual build/test evidence, schema compatibility, deterministic replay, accessibility and asset rights.

Exit gates: P0 live smoke tests and crash recovery; P1 deterministic scenario replay and state isolation; P2 profiler-backed performance, provenance review and independent QA. Split into standalone repositories only after stable interfaces, useful demos, licensing and reproducibility. Keep unpublished game content out of public repos.
