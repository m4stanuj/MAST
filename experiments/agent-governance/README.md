# MAST Agent Governance — experimental v0.1

Three standalone Python 3.10+ research primitives. No network, credentials, process execution or real agent activity.

- ARENA: compares submitted trial results on identical suite/environment/task/attempt matrices. Pass rate is primary; median elapsed time across all attempts breaks ties. Evidence hashes are caller-provided references, not verified artifacts. Costs require the same currency. No statistical confidence, sandbox, actual agent benchmark runner or hidden-test integrity yet.
- NEXUS: filters agents by authorization, online state, required capabilities and known allowance; ranks eligible agents by smoothed observed success within the same task family. Unknown allowance blocks selection until verified. Caller provides all measurements. Does not invoke providers, read quotas or bypass limits.
- SENTINEL: fail-closed logical scope policy for paths and action classes. Sensitive paths denied; destructive/external actions require approval. This is not security enforcement: real execution needs trusted sandboxing, authenticated authorization, canonical filesystem resolution, symlink/junction protection, process restrictions and audit logging. No approval token implementation or arbitrary command execution.

Run from this folder:

    python -m unittest -v test_governance

Example (synthetic data):

    from nexus import Agent, select
    from sentinel import Policy, decide
    agent = Agent("demo", frozenset({"code"}), True, True, 70, 8, 10)
    print(select([agent], {"code"}))
    print(decide(Policy(("src",), frozenset({"read"})), "read", "src/demo.py"))

Next gates: verified benchmark artifacts, real authorized host discovery, per-task-family evaluation, durable policy decisions, security threat model and integration with PRs #4–6. Compare against Harbor/Terminal-Bench, native host capabilities and OPA before adopting third-party code. No private game information included. Keep experimental until integration validation.
