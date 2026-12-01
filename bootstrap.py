#!/usr/bin/env python3
"""Universal multi-host bootstrapper for MAST (MCP servers + skills + profiles)."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
MCP_DIR = REPO_ROOT / "mcp_servers"
SKILLS_DIR = REPO_ROOT / "skills"

CORE_MCPS = [
    "memory_mcp",
    "file_mcp",
    "shell_mcp",
    "skills_mcp",
    "llm_fallback",
    "task_router_mcp",
    "mcp_doctor",
]

PROFILE_MCPS: dict[str, list[str]] = {
    "core": CORE_MCPS,
    "web": CORE_MCPS + ["browser_mcp", "scrapling_mcp", "research_mcp"],
    "media": CORE_MCPS + ["vision_mcp", "notify_mcp"],
    "security": CORE_MCPS + ["pentest_mcp", "safety"],
    "full": sorted(
        p.stem
        for p in MCP_DIR.glob("*.py")
        if not p.name.startswith("_")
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


def install_for_host(
    host: str,
    home: Path,
    mcps: list[Path],
    python_exe: str,
    dry_run: bool,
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

    return {
        "host": host,
        "skills_synced": skills_count,
        **cfg_result,
    }


def run_bootstrap(
    hosts: list[str],
    profile: str,
    home: Path,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute MAST universal installation across selected hosts."""
    mcps = resolve_mcps(profile)
    python_exe = resolve_python_executable()
    mast_home = home / ".mast"
    env_status = _ensure_env_file(mast_home, dry_run)

    target_hosts = (
        list(HOST_NAMES)
        if "all" in hosts
        else detect_hosts(home)
        if "auto" in hosts
        else hosts
    )
    if not target_hosts:
        target_hosts = ["opencode"]

    results = [
        install_for_host(h, home, mcps, python_exe, dry_run)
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
    summary = run_bootstrap(
        hosts=args.host,
        profile=args.profile,
        home=args.home,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        mode = "DRY-RUN" if summary["dry_run"] else "INSTALLED"
        print(f"[MAST {mode}] profile={summary['profile']} mcps={summary['mcp_count']} env={summary['env_status']}")
        for entry in summary["hosts"]:
            print(
                f"  - {entry['host']}: {len(entry['servers_added'])} MCPs, "
                f"{entry['skills_synced']} skills -> {entry['config_path']}"
            )
        print(f"Add free API keys in: {summary['env_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
