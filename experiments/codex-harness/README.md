# MAST Universal Adaptive Harness — experimental v0.2

One shared reasoning policy, four engineering roles, six coding-agent hosts. A dependency-free advisory router plus native configuration exporter, designed to complement MAST without changing existing installations.

## Supported template targets

Codex, Claude Code, Google Antigravity, Gemini CLI, OpenCode and Cursor. Host-specific configuration, model access and effort controls differ. See [host setup and limitations](HOSTS.md) and [research roadmap](ROADMAP.md).

## Quick start (Python 3.9+)

    python router.py --complexity 2 --uncertainty 2 --impact 1 --quota 65
    python adapters.py antigravity --bindings bindings.antigravity.example.json
    python adapters.py claude --bindings bindings.claude.example.json --out staged-claude
    python -m unittest -v test_router test_adapters

Review bindings against your actual client and account before exporting. Preview is default; export only creates a new staging directory. Review generated files and merge manually. Never overwrite existing project or global configuration. The original Codex-specific example is preserved in template/.

Scores are 0–3 for complexity, uncertainty and impact; failures 0–10. Unknown quota is the default; any supplied quota is manual and host-specific. Recommendations are not authorization or enforced execution limits.

## Status and verification

- Advisory routing and six configuration adapters implemented.
- 20 Python unit tests passed in an isolated local environment; all four tested Python files matched the corresponding committed Git blob hashes.
- All 24 default generated templates parsed as YAML/TOML locally. Syntax validation does not prove host compatibility.
- Native agent discovery, model selection, live delegation, quota integration, installer integration, durable runtime and cross-host coordination remain unverified or unimplemented.
- No private game source, credentials, billing changes or automatic execution included.

## Design principles

Preserve permissions, verify actual model availability, avoid overlapping edits, maintain evidence and checkpoints, never bypass subscription limits. The 55/35/10 workload allocation is a flexible heuristic, not a measured optimum.

See [HOSTS.md](HOSTS.md) for official documentation references and the host-by-host setup.
