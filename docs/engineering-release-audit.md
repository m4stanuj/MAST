# MAST / OMEGA engineering audit — 2026-12-14

Scope: draft PRs #4–10. This is a code-review backlog, not a full security or production certification. Dedicated CI for original PRs #5, #7, #8, #9, #10 passed before this hardening round. Repository-wide CI previously failed collecting tests/test_memory_recall.py with missing bridge_core. This branch tries python -m pytest (preserves all tests); further failures must be investigated, not suppressed.

## P0: architecture and correctness

- PR #8 overlaps all ten logical modules in PRs #9–10. Select one canonical implementation per contract after differential tests; preserve useful features from both. Do not merge competing copies or delete history. PR #8 is a candidate for its richer demo and provenance/affordance checks, not a final selection.
- PR #5 runtime: heartbeat, cancellation, blocked dependency propagation and finite numeric validation added in hardening commits. Still requires schema migrations, clock handling, transactional event outbox, worker ownership, idempotent external effects, resource locks, restart and multi-process fault tests.
- PR #6 SPEC: explicit required test coverage and conflicting evidence rejection added. Still needs durable records, source spans, task DAG and independent artifact verification.
- PR #10 EDGE: one-shot iterable loss fixed. Still needs calibrated measured budgets.
- Add common typed/versioned event and task contracts, monotonic sequence, commit/run/artifact identity, migrations, replay compatibility, transactional state and privacy classification.
- No arbitrary shell payloads. Native host permissions, trusted sandbox, authenticated approval and real filesystem containment before any automated execution. Logical SENTINEL decisions are advisory.
- Existing CI import fix must actually pass collection, full tests and lint. No disabling/skipping tests to turn CI green.

## Module-specific acceptance backlog

| Module | Missing capabilities / acceptance criteria |
|---|---|
| Adaptive Harness | Native host discovery and version-aware schemas, real delegation smoke tests, transactional install/rollback, no unsupported effort claims, budget fallback |
| Task Runtime | Durable event ledger, resource locks, lease-clock handling, cancellation acknowledgments, dependency failure recovery, crash/multiprocess tests |
| OMEGA Core | Versioned persisted events, reducer registry, snapshots, deterministic replay and migration tests |
| Anomaly | Independent observations, provenance, competing hypotheses, falsification, confidence calibration |
| Evolution | Held-out evaluation, baseline registry, reproducibility, regression veto, approved rollback |
| Social | Directed multi-dimensional ties, interaction context, decay, conflict and calibration |
| ONEIRIC | Typed proposal schema, explicit approval, revision checking, atomic commit, generated content isolation |
| Optimizer | Real traces, p99/hitch metrics, VRAM and CPU budgets, fixed hardware routes and regression comparison |
| Cinematics | Camera/sequence constraints, interruption, accessibility, narrative separation |
| Origin | Authenticated source and attribution, license records, approved snapshot versioning |
| QA | Required test matrix, independently verified artifacts, negative and integration tests, no self-reported success |
| SPEC | Versioned source spans, contradiction review, explicit coverage and dependency compiler |
| CONTEXT | Redaction, access scope, portable versioned handoff, stale commit rejection and restore tests |
| ARENA | Controlled sandbox trials, pinned tasks, verified evidence, repeated seeds, confidence intervals, comparable costs |
| TRACE | Durable append-only metadata, trusted anchored head, redaction, concurrent writer tests, OpenTelemetry mapping |
| NEXUS | Real capability registry, availability freshness, scoped authorization, empirical task-family ranking, provider failure handling |
| SENTINEL | Real executor enforcement, canonical paths, symlink/junction and race defense, approvals and denial audit |
| FORGE | Real glTF/asset fixtures, external validator proof, reproducible import, rights and budget gate |
| GENESIS | Individual schedules, deterministic RNG state, bounded interactions, long-run distribution checks |
| CANON | Per-actor discovery stage and provenance, timeline constraints, structured dialogue validation |
| EMBODIMENT | Engine nav/IK/animation/affordance integration, occupancy locking, collision tests |
| REPLAY | Versioned reducer snapshot and input, trusted event digest, external-effect isolation, divergence report |
| ATLAS | Durable graph, typed evidence and revisions, iterative traversal, access scope, contradiction handling |
| DIRECTOR | Pacing feedback and authored constraints, deterministic cooldown/selection, interruption |
| EDGE | Resource estimates vs measurements, fair budget and fallback, offline mode, overload behavior |
| PROVENANCE | Source authentication, reviewed license scope, SBOM, signed manifests, asset-byte verification |
| COMMAND CENTER | Authenticated read-only telemetry first, freshness/unknown states, scoped data, no secret fields |

## Integration gates

1. Synthetic task: SPEC required checks -> NEXUS authorized eligible agent recommendation -> Harness tier -> SENTINEL decision -> Task Runtime claim -> checkpoint -> verified evidence -> completion. No live external effects until executor policy is implemented.
2. Synthetic simulation: Core event -> observation -> hypothesis -> isolated dream proposal -> approved deterministic state change -> replay -> QA; test stale proposal and denied fact disclosure.
3. Real client smoke tests on disposable worktrees; record host version, model access, observed outcome and actual resource usage. Unknown quotas stay unknown.
4. Native engine adapters and real asset/scene fixtures; no GPU benchmark claims from synthetic estimates.
5. Package/release: shared contracts, license review, independent tests, docs, security review, reproducible package, release notes. Only split repositories after dependency direction and maintenance cost are clear.

No main merges, production release, private story data, or credentials in this audit.
