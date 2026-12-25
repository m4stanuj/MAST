# MAST — One-Command Superpowers for Any AI Coding Agent

[![CI](https://github.com/m4stanuj/MAST/actions/workflows/ci.yml/badge.svg)](https://github.com/m4stanuj/MAST/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-brightgreen.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)](https://www.python.org/)
[![MCP Servers](https://img.shields.io/badge/MCP%20servers-17-00E5FF.svg)](#capability-profiles)
[![Skills](https://img.shields.io/badge/skills-28-blueviolet.svg)](#supported-hosts)

**Drop 17 runnable MCP servers (+ 4 utility modules), 28 reusable skills, 3-tier persistent memory, stealth web scraping, KairoCut video tooling, and free-first multi-provider LLM routing into Claude Code, Antigravity, OpenCode, Gemini CLI, Cursor, or Codex with a single command.**

Zero subscription lock-in. Works on **Windows, macOS, and Linux**. Non-destructive: existing MCP configs are backed up (`.mast.bak`) and existing `.env` keys are never overwritten.

<p align="center">
  <img src="assets/mast-demo.gif" alt="MAST universal bootstrapper demo" width="840" />
</p>

---

## Quick Start (30 Seconds)

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/m4stanuj/MAST/main/install.ps1 | iex
```

**macOS / Linux:**
```bash
curl -fsSL https://raw.githubusercontent.com/m4stanuj/MAST/main/install.sh | bash
```

**Preview first without touching any files (`--dry-run`):**
```bash
git clone --depth 1 https://github.com/m4stanuj/MAST.git && cd MAST
python bootstrap.py --host auto --profile core --dry-run
```

**Or run as an installable CLI (`mast`), verify health (`--doctor`), sync portable rules (`--rules`), or cleanly rollback (`--uninstall`):**
```bash
pip install -e .
mast --host auto --profile core --rules   # wire MCPs, skills & AGENTS.md/CLAUDE.md
mast --doctor                             # verify Python, tools & wired MCP paths
mast --host all --uninstall               # cleanly remove mast-* entries (keeps yours)
```

Then add any free API key(s) to `~/.mast/.env` (optional — `SMART_KEY_1=...` auto-detects provider prefixes):

| Provider | Key Prefix | Free Tier | Best For |
|---|---|---|---|
| **Groq** | `gsk_` | Free tier | Ultra-low-latency reasoning & code |
| **NVIDIA NIM** | `nvapi-` | Free dev credits | Coding, DeepSeek/Llama, security |
| **Google Gemini** | `AIza` | Free tier | Multimodal vision & long context |
| **Mistral** | `msk-` | Free tier | Writing & structured JSON |
| **Cerebras** | `csk-` | Free tier | High-TPS generation |
| **OpenRouter** | `sk-or-` | `:free` models | Model fallback & routing |

---

## Supported Hosts

`bootstrap.py` auto-detects installed agents on your machine, or lets you target specific ones with `--host`:

| Host | Flag | Config Wired | Skills Synced |
|---|---|---|---|
| **Antigravity** | `--host antigravity` | `~/.gemini/config/mcp_config.json` | `~/.gemini/config/skills/` |
| **Claude Code** | `--host claude` | `~/.claude.json` | `~/.claude/skills/` |
| **OpenCode** | `--host opencode` | `~/.config/opencode/opencode.json` | `~/.config/opencode/skills/` |
| **Gemini CLI** | `--host gemini` | `~/.gemini/settings.json` | `~/.gemini/skills/` |
| **Cursor** | `--host cursor` | `~/.cursor/mcp.json` | `~/.cursor/skills/` |
| **Codex** | `--host codex` | `~/.codex/config.toml` | `~/.codex/skills/` |

Wire everything at once:
```bash
python bootstrap.py --host all --profile full
```

---

## Capability Profiles

Choose a lean profile so smaller/faster models don't drown in tool schemas:

| Profile | Flag | Included MCP Servers |
|---|---|---|
| **Core** *(default)* | `--profile core` | `memory_mcp`, `file_mcp`, `shell_mcp`, `skills_mcp`, `task_router_mcp` |
| **Web & Research** | `--profile web` | `core` + `browser_mcp`, `scrapling_mcp`, `research_mcp` |
| **Media & Vision** | `--profile media` | `core` + `vision_mcp`, `notify_mcp`, `kairocut_mcp` |
| **Security (Authorized)** | `--profile security` | `core` + `pentest_mcp` |
| **Full Stack** | `--profile full` | All 17 runnable MCP servers in `mcp_servers/` (+ 4 utility modules) |

---

## Demos

Run `python -m bridge_core.task_queue --drill` to verify local checkpoint recovery and snapshot restoration. See the [queue guide](docs/local-task-queue.md) for worker and privacy boundaries.

Run the offline-safe quickstart demo (exercises `bootstrap.py --dry-run`, capability profile resolution, and the MCP server/tool registry without modifying host configs):

```bash
python demos/quickstart_demo.py
```

---

## Architecture

<p align="center">
  <img src="assets/mast-architecture.svg" alt="MAST Architecture Diagram" width="900" />
</p>

```
MAST/
├── bootstrap.py         # Cross-platform universal host + profile installer
├── install.ps1          # Windows 1-line bootstrapper
├── install.sh           # Linux/macOS 1-line bootstrapper
├── mcp_servers/         # 17 runnable MCP servers + 4 utility modules (safety, llm_fallback, mcp_doctor, setup_mcp)
├── bridge_core/         # Core Python modules (3-tier memory, smart brain, recon, vuln, scheduler)
├── skills/              # 28 portable SKILL.md workflows
├── agents/              # Multi-agent role specs
├── config/              # Default OpenCode & agent config templates
├── tests/               # Deterministic unit tests for bootstrapper & host merging
└── docs/                # Architecture notes, ecosystem map, and devlog
```

---

## Safety & Security

- **Non-destructive installs:** Existing host configs are backed up (`*.mast.bak`) and existing MCP entries are preserved.
- **No hardcoded secrets:** Keys live strictly in `~/.mast/.env` (never committed).
- **Authorized security tooling:** `pentest_mcp` and `bridge_core/recon.py` are intended strictly for authorized targets. See [SECURITY.md](SECURITY.md).

---

## FAQ

**How is MAST different from methodology-only skill packs?**
Skill packs teach an agent *process* (like TDD or planning). MAST ships both **28 workflow skills** and **17 runnable local MCP servers** (+ 4 utility modules for safety, LLM fallback, doctor diagnostics, and setup) plus a universal cross-platform installer.

**Will this overwrite my existing Claude Code, Cursor, or OpenCode MCP config?**
No. `bootstrap.py` backs up any existing config to `*.mast.bak` and merges `mast-*` entries alongside your existing servers. Run `mast --host all --uninstall` anytime to cleanly remove only `mast-*` entries.

**Does MAST require paid API keys?**
No. You can run entirely on free-tier providers (Groq, NVIDIA NIM, Google Gemini, Mistral, Cerebras, OpenRouter `:free`) using `SMART_KEY_1=...` prefix auto-detection in `~/.mast/.env`.

---

## Contributing

PRs for new host adapters, MCP servers, skills, and tests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

### Collaborate with the M4ST community

Independent builders are welcome to work alongside MAST without adopting the entire stack or giving up ownership of their own projects. Start with the [open collaboration and contributor onboarding issue](https://github.com/m4stanuj/MAST/issues/13), choose a small task, or share reproducible feedback.

Active collaboration tracks: [LLM router conformance and benchmarks](https://github.com/m4stanuj/mast-llm-router/issues/4) and [offline defensive reporting and fork interoperability](https://github.com/m4stanuj/cai-osint/issues/2). No paid API keys or private data are needed for these starter tracks. Accepted contributions are credited under the applicable project license.

## License

MIT — see [LICENSE](LICENSE).
