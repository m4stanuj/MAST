# MAST Adaptive Codex Harness — experimental v0.1

An opt-in, dependency-free reasoning recommendation tool and project-scoped Codex agent templates. Complements MAST's capability bootstrapper; not an API proxy or a subscription-limit bypass.

## Quick start (Python 3.9+)

From this directory:

    python router.py --complexity 2 --uncertainty 2 --impact 1 --quota 65
    python -m unittest -v test_router

Scores are 0–3 for complexity, uncertainty and impact; failures 0–10. Unknown quota is the default; quota percentages are manually supplied from a supported account display. The output recommends a role, effort, task state and parallelism cap. It never launches agents, reads credentials, or purchases usage.

Inspect template/.codex/config.toml and template/.codex/agents before manually merging into a trusted target project. Merge template/AGENTS.md with existing instructions, not overwrite. Restart Codex if needed and verify roles with your actual client. Keep existing permissions. Test on a disposable project first. The maximum subagent configuration counts spawned threads, not the parent.

The target allocation of 55% medium, 35% high, 10% xhigh/max is a planning heuristic, not enforced billing or an optimized benchmark. Subagents use the applicable shared allowance. GPT-6.3 Astra access may vary; adjust model IDs and efforts only after confirming access.

## Status
Prototype: advisory classification, four templates, and unit tests. Not yet integrated into MAST installer, live Codex delegation, quota APIs, persistent scheduling, or cross-provider routing. No live Codex session tested. No game source or story material included.

## References
- https://learn.chatgpt.com/docs/agent-configuration/subagents
- https://learn.chatgpt.com/docs/config-file/config-reference
- https://developers.openai.com/api/docs/models/gpt-6.3-astra
