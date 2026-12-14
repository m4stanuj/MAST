# MAST Engineering Foundation — experimental v0.1

Dependency-free Python 3.9+ research primitives for SPEC, CONTEXT and TRACE. No host execution, credentials, external requests, or private game data.

## Run

    python -m unittest -v test_engineering

## SPEC
Explicit requirement IDs, supersession, code/test/artifact references bound to a requirement revision and commit. Report summarizes submitted evidence only; it does not verify artifacts, guarantee coverage, extract documents, or resolve semantic contradictions. A declared nonempty required test set must be covered before a pass; conflicting submissions for the same test identity are rejected. Durable storage, authenticated artifacts and independently validated test sets remain release gates.

## CONTEXT
Deterministic metadata-only handoff with commit, paths, decision IDs, test IDs, blockers and next task. Rejects absolute/traversal paths; it never reads referenced files. IDs and filenames can still contain sensitive data: review/redact input before exporting. Not a full secret detector or cross-host memory system.

## TRACE
Correlated hash-linked in-memory events. Detects accidental modifications to a supplied chain; not signed, durable, or tamper-proof. Truncation of the end or recomputation of the entire chain is not detected. OpenTelemetry integration, persistent storage, redaction and concurrency remain pending.

## Example

    from engineering import Spec, handoff, Trace
    s = Spec()
    revision = s.add("R1", "Render a synthetic demo")
    commit = "a" * 40  # illustrative, not an actual Git commit
    print(s.report(commit))
    print(handoff(commit, "T1", "T2", ["demo.py"], [], [], []))
    t = Trace()
    t.emit("T1", "run1", "start", "pending")
    print(t.export())

## Roadmap
Integrate with the task runtime (PR #5) and adaptive harness (PR #4) only after interfaces stabilize. Next build ARENA benchmark records, NEXUS capability selection and SENTINEL policy checks. Reuse existing standards where appropriate: MarkItDown, OpenTelemetry GenAI, OpenInference. Check licensing and compatibility before adding third-party code. Keep game narrative and private infrastructure out of this public experiment. No standalone release or live agent integration claimed.
