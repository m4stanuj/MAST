# MAST / OMEGA Foundation — experimental v0.1

Independent research sandbox for the MAST Task Runtime and nine OMEGA systems. No game assets, private lore, cloud credentials, or real-agent records. Python standard library only.

Run from this directory:

    python -m unittest -v test_foundation

## Scope

| Project | Initial primitive | Next gate |
| --- | --- | --- |
| MAST Task Runtime | SQLite queue, DAG dependencies, lease fencing, retry and checkpoints | Worker/heartbeat, cancellation, failure propagation, integration |
| OMEGA Core | ordered serialized event log | durable journal, versioned schema, replay equivalence |
| OMEGA Anomaly | evidence and contested hypotheses | provenance, independent observation, evaluation |
| OMEGA Evolution | candidate regression gate | benchmark runner, rollback and version registry |
| OMEGA Social | directed bounded relationships | goals, scheduling and calibrated interaction |
| ONEIRIC | isolated state and approved proposal | scene graph, deterministic generation, level integration |
| OMEGA Optimizer | measured frame and VRAM report | actual Unreal profiling, asset measurements |
| OMEGA Cinematics | priority and cooldown selection | camera constraints, sequencing, accessibility |
| OMEGA Origin | approved public manifest | validated source records, disclosure and version history |
| OMEGA QA | explicit evidence gate | automated build/functional tests, artifact verification |

Adaptive Harness lives in the separate experimental PR #4. The intended integration is to claim a task, classify it with the harness, delegate through a supported authorized host, collect evidence, then finish or retry. No automatic delegation is implemented here. Completion evidence is recorded, not independently authenticated. Lease expiry can cause duplicate external effects; handlers must be idempotent before execution is enabled. Heartbeat renewal, cancellation and transitive failed-dependency blocking are implemented. Cancellation fences database writes but cannot stop external effects. Blocked tasks are terminal in this prototype; resubmission requires a new task ID. Explicit clock overrides are for trusted tests only. The queue is local, trusted-input only; never expose it directly as a remote API.

These are first-pass primitives, not ten finished engines. The modules intentionally remain in one experimental folder until interfaces and acceptance tests stabilize. No production Unreal integration or GPU benchmark is claimed. Keep draft until CI and local host validation.
