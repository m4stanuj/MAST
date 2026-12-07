"""Structural integrity tests for the MAST operator repository."""

import json
import py_compile
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_core_files_and_counts() -> None:
    """Verify SOUL identity, installer, skills, MCP servers, and bridge modules exist."""
    assert (ROOT / "SOUL_MAST.md").is_file()
    assert (ROOT / "install.ps1").is_file()

    mcp_modules = [p for p in (ROOT / "mcp_servers").glob("*.py") if p.name != "_mcp_base.py"]
    skill_files = list((ROOT / "skills").glob("*/SKILL.md"))
    bridge_modules = list((ROOT / "bridge_core").glob("*.py"))

    assert len(mcp_modules) == 20
    assert len(skill_files) == 28
    assert len(bridge_modules) == 14


def test_json_configs_valid() -> None:
    """Verify every shipped JSON configuration file parses cleanly."""
    json_files = [
        p
        for p in ROOT.rglob("*.json")
        if ".git" not in p.parts and ".pytest_cache" not in p.parts
    ]
    assert json_files
    for json_path in json_files:
        raw = json_path.read_text(encoding="utf-8")
        if json_path.name == "opencode.json":
            raw = re.sub(r"^\s*//.*$", "", raw, flags=re.MULTILINE)
        json.loads(raw)


def test_python_modules_compile() -> None:
    """Verify all Python modules under mcp_servers and bridge_core compile cleanly."""
    for folder in ("mcp_servers", "bridge_core"):
        for py_file in (ROOT / folder).glob("*.py"):
            py_compile.compile(str(py_file), doraise=True)
