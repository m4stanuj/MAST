# MAST Universal Adaptive Harness — v0.2 prototype

One advisory policy, four roles, six project-scoped host adapters. The router recommends effort tiers and delegation caps. Adapters generate four native agent definitions for a chosen host. They do not start agents or enforce usage limits. There is no claim of equivalent intelligence or billing between providers.

| Host | Project path | Binding mechanism |
| --- | --- | --- |
| Codex | .codex/agents | model / model_reasoning_effort |
| Claude Code | .claude/agents | model / effort |
| Antigravity App/CLI | .agents/agents | inherit / flash / pro; thinking configured separately in host |
| Gemini CLI | .gemini/agents | model; generation overrides reviewed separately |
| OpenCode | .opencode/agents | provider/model#variant |
| Cursor | .cursor/agents | model; verify current host version and actual selected variant |

## Quick start

From this experimental directory, Python 3.9+:

    python adapters.py antigravity
    python adapters.py claude --out staged-claude
    python adapters.py codex --bindings bindings.codex.example.json --out staged-codex
    python -m unittest -v test_router test_adapters

Preview is default. Export requires a new directory, never overwrites existing files, and does not edit an active project. Review and copy only the desired generated files into the target project's corresponding native path. Stop if a filename conflicts; merge manually after backing up. Restart/reload the host, confirm role discovery, and test on a disposable project. The existing template/ directory remains the original Codex-specific example.

The default exporter does not pin models or effort: all four roles are behavioral until model bindings are supplied and verified. Use a JSON object keyed by medium, high, xhigh, max. Each role may specify a model; Codex and Claude may also specify effort. Omitting a key leaves the host default intact. Unsupported effort fields are rejected for other hosts instead of silently ignored.

For Antigravity choose flash/pro/inherit and set actual thinking depth via its documented settings; Gemini CLI generation settings must be configured separately for the selected model. For OpenCode use a model ID/variant shown in your local model selector. Cursor exact variants may differ by client. No subscriptions or API credentials are read, shared, or purchased by this tool.

## Parent integration

Manually merge the existing template/AGENTS.md routing policy into the host's project instructions (CLAUDE.md, GEMINI.md, AGENTS.md, or native rules as applicable). Keep router.py available to the parent. Before each delegation, run router.py with task ratings and known quota, or omit quota if unknown. Use the recommended role only if state is recommend; otherwise preserve a checkpoint. Treat max_subagents as an advisory cap, not an enforced global lock. The parent remains responsible for file ownership, approval gates, and verification.

Security: generated review roles request read-only work in instructions, not an enforced sandbox. Preserve host permissions; configure native read-only enforcement separately where supported. No live host execution or automatic file installation is implemented.

## Official references (reviewed 2026-12-13)

- https://learn.chatgpt.com/docs/agent-configuration/subagents
- https://code.claude.com/docs/en/sub-agents
- https://antigravity.google/docs/subagents/
- https://antigravity.google/docs/models/
- https://geminicli.com/docs/core/subagents/
- https://opencode.ai/docs/agents/
- https://cursor.com/changelog/2-4

## Next validation gates

Run native discovery, delegated smoke tasks and evidence collection on each supported client. Add an explicit capability registry, host version discovery, safe install/rollback, durable task DAG, concurrent ownership locks, and a shared benchmark suite. Until then this remains an opt-in configuration exporter and advisory router, not a universal autonomous runtime.
