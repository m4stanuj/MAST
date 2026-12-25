#!/usr/bin/env python3
"""Universal multi-host bootstrapper for MAST (MCP servers + skills + profiles)."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
MCP_DIR = REPO_ROOT / "mcp_servers"
SKILLS_DIR = REPO_ROOT / "skills"
RULES_TEMPLATE = REPO_ROOT / "templates" / "AGENTS.md"

UTILITY_SCRIPTS = {"safety", "llm_fallback", "mcp_doctor", "setup_mcp"}

CORE_MCPS = [
    "memory_mcp",
    "file_mcp",
    "shell_mcp",
    "skills_mcp",
    "task_router_mcp",
]

PROFILE_MCPS: dict[str, list[str]] = {
    "core": CORE_MCPS,
    "web": CORE_MCPS + ["browser_mcp", "scrapling_mcp", "research_mcp"],
    "media": CORE_MCPS + ["vision_mcp", "notify_mcp", "kairocut_mcp"],
    "security": CORE_MCPS + ["pentest_mcp"],
    "full": sorted(
        p.stem
        for p in MCP_DIR.glob("*.py")
        if not p.name.startswith("_") and p.stem not in UTILITY_SCRIPTS
    ),
}

HOST_NAMES = ("antigravity", "claude", "opencode", "gemini", "cursor", "codex")


def detect_hosts(home: Path) -> list[str]:
    """Return host identifiers whose config directories already exist under `home`."""
    candidates = {
        "antigravity": home / ".gemini" / "config",
        "claude": home / ".claude",
        "opencode": home / ".config" / "opencode",
        "gemini": home / ".gemini",
        "cursor": home / ".cursor",
        "codex": home / ".codex",
    }
    found = [name for name, path in candidates.items() if path.exists()]
    if "antigravity" in found and "gemini" in found and not (home / ".gemini" / "settings.json").exists():
        found.remove("gemini")
    return found


def resolve_python_executable() -> str:
    """Return the current Python executable path with forward slashes for JSON portability."""
    return sys.executable.replace("\\", "/")


def resolve_mcps(profile: str) -> list[Path]:
    """Resolve existing MCP server script paths for the requested profile."""
    names = PROFILE_MCPS[profile]
    resolved: list[Path] = []
    for name in names:
        if name in UTILITY_SCRIPTS:
            continue
        candidate = MCP_DIR / f"{name}.py"
        if candidate.is_file():
            resolved.append(candidate)
    return resolved


def _backup_if_exists(path: Path) -> None:
    if path.exists():
        backup = path.with_suffix(path.suffix + ".mast.bak")
        shutil.copy2(path, backup)


def _merge_json_config(
    config_path: Path,
    top_key: str,
    entries: dict[str, Any],
    dry_run: bool,
) -> dict[str, Any]:
    existing: dict[str, Any] = {}
    if config_path.is_file():
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except (OSError, json.JSONDecodeError):
            existing = {}

    section = existing.get(top_key)
    if not isinstance(section, dict):
        section = {}
    merged_section = {**section, **entries}
    existing[top_key] = merged_section

    if not dry_run:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        _backup_if_exists(config_path)
        config_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")

    return {"config_path": str(config_path), "servers_added": sorted(entries.keys())}


def _merge_codex_toml(
    config_path: Path,
    mcps: list[Path],
    python_exe: str,
    dry_run: bool,
) -> dict[str, Any]:
    existing = config_path.read_text(encoding="utf-8") if config_path.is_file() else ""
    added: list[str] = []
    blocks: list[str] = []

    for script in mcps:
        server_name = f"mast-{script.stem.replace('_', '-')}"
        header = f"[mcp_servers.{server_name}]"
        if header in existing:
            continue
        script_posix = script.as_posix()
        blocks.append(
            f'\n{header}\ncommand = "{python_exe}"\nargs = ["{script_posix}"]\n'
        )
        added.append(server_name)

    if not dry_run and blocks:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        _backup_if_exists(config_path)
        new_content = existing.rstrip() + "\n" + "".join(blocks)
        config_path.write_text(new_content.lstrip("\n"), encoding="utf-8")

    return {"config_path": str(config_path), "servers_added": added}


def _sync_skills(target_dir: Path, dry_run: bool) -> int:
    if not SKILLS_DIR.is_dir():
        return 0
    skill_dirs = [d for d in SKILLS_DIR.iterdir() if d.is_dir()]
    if dry_run:
        return len(skill_dirs)
    target_dir.mkdir(parents=True, exist_ok=True)
    for skill_dir in skill_dirs:
        dest = target_dir / skill_dir.name
        shutil.copytree(skill_dir, dest, dirs_exist_ok=True)
    return len(skill_dirs)


def _ensure_env_file(mast_home: Path, dry_run: bool) -> str:
    env_target = mast_home / ".env"
    env_example = REPO_ROOT / ".env.example"
    if env_target.exists():
        return "preserved"
    if not env_example.is_file():
        return "missing_example"
    if not dry_run:
        mast_home.mkdir(parents=True, exist_ok=True)
        shutil.copy2(env_example, env_target)
    return "created"


def _sync_rules(host: str, home: Path, dry_run: bool) -> str | None:
    if not RULES_TEMPLATE.is_file():
        return None
    targets = {
        "antigravity": home / ".gemini" / "config" / "AGENTS.md",
        "claude": home / ".claude" / "CLAUDE.md",
        "opencode": home / ".config" / "opencode" / "AGENTS.md",
        "gemini": home / ".gemini" / "GEMINI.md",
        "cursor": home / ".cursor" / "rules" / "mast.mdc",
        "codex": home / ".codex" / "AGENTS.md",
    }
    dest = targets.get(host)
    if dest is None:
        return None
    if not dry_run:
        dest.parent.mkdir(parents=True, exist_ok=True)
        _backup_if_exists(dest)
        shutil.copy2(RULES_TEMPLATE, dest)
    return str(dest)


def _host_config_spec(host: str, home: Path) -> tuple[Path, str]:
    specs = {
        "antigravity": (home / ".gemini" / "config" / "mcp_config.json", "mcpServers"),
        "claude": (home / ".claude.json", "mcpServers"),
        "opencode": (home / ".config" / "opencode" / "opencode.json", "mcp"),
        "gemini": (home / ".gemini" / "settings.json", "mcpServers"),
        "cursor": (home / ".cursor" / "mcp.json", "mcpServers"),
        "codex": (home / ".codex" / "config.toml", "toml"),
    }
    return specs[host]


def uninstall_for_host(host: str, home: Path, dry_run: bool = False) -> dict[str, Any]:
    """Remove `mast-*` MCP entries from a host config while keeping user servers intact."""
    config_path, top_key = _host_config_spec(host, home)
    removed: list[str] = []
    if not config_path.is_file():
        return {"host": host, "config_path": str(config_path), "servers_removed": removed}

    if top_key == "toml":
        lines = config_path.read_text(encoding="utf-8").splitlines(keepends=True)
        kept: list[str] = []
        skip_block = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("["):
                if stripped.startswith("[mcp_servers.mast-") and stripped.endswith("]"):
                    removed.append(stripped[len("[mcp_servers.") : -1])
                    skip_block = True
                    continue
                skip_block = False
            if not skip_block:
                kept.append(line)
        if not dry_run and removed:
            _backup_if_exists(config_path)
            config_path.write_text("".join(kept).strip() + "\n" if kept else "", encoding="utf-8")
    else:
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"host": host, "config_path": str(config_path), "servers_removed": removed}
        section = loaded.get(top_key) if isinstance(loaded, dict) else None
        if isinstance(section, dict):
            mast_keys = sorted(k for k in section if k.startswith("mast-"))
            for key in mast_keys:
                removed.append(key)
                del section[key]
            if not dry_run and removed:
                _backup_if_exists(config_path)
                config_path.write_text(json.dumps(loaded, indent=2) + "\n", encoding="utf-8")

    return {"host": host, "config_path": str(config_path), "servers_removed": removed}


def run_doctor(home: Path) -> dict[str, Any]:
    """Check runtime prerequisites, .env presence, and wired MAST MCP script paths."""
    env_path = home / ".mast" / ".env"
    tools = {
        "python": sys.version.split()[0],
        "git": shutil.which("git") is not None,
        "node": shutil.which("node") is not None,
    }
    host_reports: list[dict[str, Any]] = []
    for host in detect_hosts(home):
        config_path, top_key = _host_config_spec(host, home)
        wired = 0
        missing_scripts: list[str] = []
        if config_path.is_file() and top_key != "toml":
            try:
                loaded = json.loads(config_path.read_text(encoding="utf-8"))
                section = loaded.get(top_key, {}) if isinstance(loaded, dict) else {}
                if isinstance(section, dict):
                    for name, cfg in section.items():
                        if not name.startswith("mast-") or not isinstance(cfg, dict):
                            continue
                        wired += 1
                        cmd = cfg.get("command")
                        args = cfg.get("args", [])
                        script = args[0] if isinstance(cmd, str) and args else (cmd[1] if isinstance(cmd, list) and len(cmd) > 1 else None)
                        if script and not Path(script).is_file():
                            missing_scripts.append(f"{name}: {script}")
            except (OSError, json.JSONDecodeError):
                pass
        host_reports.append({
            "host": host,
            "config_exists": config_path.is_file(),
            "wired_mast_mcps": wired,
            "missing_scripts": missing_scripts,
        })

    healthy = all(not r["missing_scripts"] for r in host_reports) and sys.version_info >= (3, 9)
    return {
        "healthy": healthy,
        "platform": platform.system(),
        "tools": tools,
        "env_exists": env_path.is_file(),
        "env_path": str(env_path),
        "hosts": host_reports,
    }


def install_for_host(
    host: str,
    home: Path,
    mcps: list[Path],
    python_exe: str,
    dry_run: bool,
    sync_rules: bool = False,
) -> dict[str, Any]:
    """Install MAST MCP entries and skills into a single target host."""
    standard_entries = {
        f"mast-{s.stem.replace('_', '-')}": {
            "command": python_exe,
            "args": [s.as_posix()],
        }
        for s in mcps
    }
    opencode_entries = {
        f"mast-{s.stem.replace('_', '-')}": {
            "type": "local",
            "command": [python_exe, s.as_posix()],
            "enabled": True,
        }
        for s in mcps
    }

    if host == "antigravity":
        cfg_result = _merge_json_config(
            home / ".gemini" / "config" / "mcp_config.json",
            "mcpServers",
            standard_entries,
            dry_run,
        )
        skills_count = _sync_skills(home / ".gemini" / "config" / "skills", dry_run)
    elif host == "claude":
        cfg_result = _merge_json_config(
            home / ".claude.json",
            "mcpServers",
            standard_entries,
            dry_run,
        )
        skills_count = _sync_skills(home / ".claude" / "skills", dry_run)
    elif host == "opencode":
        cfg_result = _merge_json_config(
            home / ".config" / "opencode" / "opencode.json",
            "mcp",
            opencode_entries,
            dry_run,
        )
        skills_count = _sync_skills(home / ".config" / "opencode" / "skills", dry_run)
    elif host == "gemini":
        cfg_result = _merge_json_config(
            home / ".gemini" / "settings.json",
            "mcpServers",
            standard_entries,
            dry_run,
        )
        skills_count = _sync_skills(home / ".gemini" / "skills", dry_run)
    elif host == "cursor":
        cfg_result = _merge_json_config(
            home / ".cursor" / "mcp.json",
            "mcpServers",
            standard_entries,
            dry_run,
        )
        skills_count = _sync_skills(home / ".cursor" / "skills", dry_run)
    elif host == "codex":
        cfg_result = _merge_codex_toml(
            home / ".codex" / "config.toml",
            mcps,
            python_exe,
            dry_run,
        )
        skills_count = _sync_skills(home / ".codex" / "skills", dry_run)
    else:
        raise ValueError(f"Unsupported host: {host}")

    rules_path = _sync_rules(host, home, dry_run) if sync_rules else None

    return {
        "host": host,
        "skills_synced": skills_count,
        "rules_path": rules_path,
        **cfg_result,
    }


def _resolve_target_hosts(hosts: list[str], home: Path) -> list[str]:
    if "all" in hosts:
        return list(HOST_NAMES)
    if "auto" in hosts:
        detected = detect_hosts(home)
        return detected if detected else ["opencode"]
    return hosts


def run_bootstrap(
    hosts: list[str],
    profile: str,
    home: Path,
    dry_run: bool = False,
    sync_rules: bool = False,
) -> dict[str, Any]:
    """Execute MAST universal installation across selected hosts."""
    mcps = resolve_mcps(profile)
    python_exe = resolve_python_executable()
    mast_home = home / ".mast"
    env_status = _ensure_env_file(mast_home, dry_run)
    target_hosts = _resolve_target_hosts(hosts, home)

    results = [
        install_for_host(h, home, mcps, python_exe, dry_run, sync_rules=sync_rules)
        for h in target_hosts
    ]
    return {
        "platform": platform.system(),
        "profile": profile,
        "dry_run": dry_run,
        "env_status": env_status,
        "env_path": str(mast_home / ".env"),
        "mcp_count": len(mcps),
        "hosts": results,
    }


def run_uninstall(hosts: list[str], home: Path, dry_run: bool = False) -> dict[str, Any]:
    """Remove `mast-*` MCP entries from selected hosts."""
    target_hosts = _resolve_target_hosts(hosts, home)
    results = [uninstall_for_host(h, home, dry_run=dry_run) for h in target_hosts]
    return {"dry_run": dry_run, "hosts": results}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bootstrap MAST MCP servers and skills into any AI coding host."
    )
    parser.add_argument(
        "--host",
        nargs="+",
        default=["auto"],
        choices=[*HOST_NAMES, "auto", "all"],
        help="Target host(s) to configure (default: auto-detect installed hosts).",
    )
    parser.add_argument(
        "--profile",
        default="core",
        choices=sorted(PROFILE_MCPS.keys()),
        help="Capability profile to wire (default: core).",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=Path.home(),
        help="Override home directory (useful for testing).",
    )
    parser.add_argument(
        "--rules",
        action="store_true",
        help="Also sync portable MAST AGENTS.md/CLAUDE.md/GEMINI.md rules to target hosts.",
    )
    parser.add_argument(
        "--doctor",
        action="store_true",
        help="Run health checks across prerequisites, .env, and wired MCP server paths.",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove mast-* MCP entries from target host configs (preserves user servers).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview planned changes without writing files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON summary.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.doctor:
        report = run_doctor(args.home)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            status = "HEALTHY" if report["healthy"] else "ISSUES_FOUND"
            print(f"[MAST DOCTOR: {status}] python={report['tools']['python']} git={report['tools']['git']} node={report['tools']['node']} env={report['env_exists']}")
            for h in report["hosts"]:
                print(f"  - {h['host']}: wired={h['wired_mast_mcps']} missing={len(h['missing_scripts'])}")
        return 0 if report["healthy"] else 1

    if args.uninstall:
        summary = run_uninstall(args.host, args.home, dry_run=args.dry_run)
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            mode = "DRY-RUN" if summary["dry_run"] else "UNINSTALLED"
            print(f"[MAST {mode}]")
            for entry in summary["hosts"]:
                print(f"  - {entry['host']}: removed {len(entry['servers_removed'])} MCPs from {entry['config_path']}")
        return 0

    summary = run_bootstrap(
        hosts=args.host,
        profile=args.profile,
        home=args.home,
        dry_run=args.dry_run,
        sync_rules=args.rules,
    )
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        mode = "DRY-RUN" if summary["dry_run"] else "INSTALLED"
        print(f"[MAST {mode}] profile={summary['profile']} mcps={summary['mcp_count']} env={summary['env_status']}")
        for entry in summary["hosts"]:
            rules_note = f", rules -> {entry['rules_path']}" if entry.get("rules_path") else ""
            print(
                f"  - {entry['host']}: {len(entry['servers_added'])} MCPs, "
                f"{entry['skills_synced']} skills -> {entry['config_path']}{rules_note}"
            )
        print(f"Add free API keys in: {summary['env_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
