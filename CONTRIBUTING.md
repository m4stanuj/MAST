# Contributing to MAST

MAST is a local-first AI operator system built around MCP tooling, routing, memory, automation, and defensive workflows. Contributions should make the stack more reliable, reproducible, and safe to run.

## First contribution

Start at the [open collaboration issue](https://github.com/m4stanuj/MAST/issues/13). No invitation, paid subscription, full-stack installation, or prior contribution is required.

| Track | Starter task | What to submit |
| --- | --- | --- |
| Setup | Run the documented core-profile dry run in an isolated environment | Host and Python version, redacted expected/actual output |
| Documentation | Check a single quickstart or uninstall instruction | Small correction with verification steps |
| Routing | Review a [synthetic provider fixture](https://github.com/m4stanuj/mast-llm-router/pull/5) | One useful case or reproducible observation |
| Defensive security | Review the [offline report fixture track](https://github.com/m4stanuj/cai-osint/issues/2) | Synthetic fixture or mock-only test |
| Interoperability | Test a local MCP tool against an independently chosen supported host | Versions, reproduction and limitations |

Comment on an existing task before beginning substantial work to avoid duplication. Questions, negative results and small fixes are welcome. Do not execute unreviewed installation scripts; prefer source inspection and the documented dry-run path.

## Working together

- Participation is voluntary. Independent builders retain their own projects and decide whether to collaborate further.
- Review ideas on their technical merits. Be respectful, welcome different skill levels and give credit for accepted work.
- No harassment, discriminatory conduct, unsolicited promotion, repeated unwanted contact or publication of private information.
- Do not imply affiliation, employment, endorsement or a partnership without mutual agreement.
- For conduct concerns, contact the repository maintainer privately using a contact method they publish. Do not post sensitive details in a public issue. Use SECURITY.md for vulnerability reports.
- No response-time, employment, compensation or mentorship guarantee is implied. Maintainers may decline changes with an explanation when feasible.

## Good Contribution Types

- Documentation that makes setup, safety, or architecture easier to understand.
- Small tests for routing, memory, safety checks, and config loading.
- Safer defaults for command execution, browser automation, API key handling, and scan scope.
- Examples that use placeholders and local/demo targets only.
- CI improvements that verify syntax, tests, and secret hygiene.
- Bug fixes that are narrow, explained, and easy to review.

## Safety Rules

- Do not add code or docs that enable unauthorized access, stealth, credential theft, or scanning third-party systems without permission.
- Security examples must use localhost, owned lab targets, CTFs, or clearly authorized scopes.
- Never commit real API keys, tokens, cookies, browser profiles, session files, or private target data.
- Keep risky actions behind explicit user confirmation or scope checks.

## Development Flow

1. Fork or branch from `main`.
2. Keep the change small and focused.
3. Run the relevant checks locally when possible.
4. Add or update docs/tests when behavior changes.
5. Open a pull request with:
   - What changed.
   - Why it matters.
   - How it was tested.
   - Any safety or compatibility notes.

## Local Checks

```bash
python -m compileall mcp_servers bridge_core
```

If you add tests:

```bash
python -m pytest tests -q
```

## Commit Style

Use clear, simple commit messages:

- `docs: clarify MCP setup`
- `test: add router safety checks`
- `fix: mask provider keys in logs`
- `ci: add secret scan`

## Review Priorities

MAST favors changes that improve:

- Reproducibility.
- Local-first operation.
- Defensive security posture.
- Setup clarity.
- Runtime resilience under free-tier APIs and consumer hardware.
