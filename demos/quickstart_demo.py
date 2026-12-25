"""Offline-safe quickstart demo for MAST.

Exercises:
1. Capability profile resolution (`bootstrap.resolve_mcps`) across all 5 profiles
2. Non-destructive `bootstrap.run_bootstrap(..., dry_run=True)` simulation
3. Tool registry inspection (e.g. `kairocut_mcp` 7-tool dispatch table)
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bootstrap  # noqa: E402


def main() -> None:
    print("=== MAST Offline Quickstart Demo ===")

    # 1. Profile resolution
    print("\n[1] Capability Profile Resolution:")
    for profile in ("core", "web", "media", "security", "full"):
        mcps = bootstrap.resolve_mcps(profile)
        names = [p.stem for p in mcps]
        print(f"  - {profile:8s}: {len(mcps):2d} MCP servers -> {names}")

    # 2. Dry-run bootstrap simulation in an isolated temp home
    print("\n[2] Bootstrap --dry-run Simulation:")
    with tempfile.TemporaryDirectory(prefix="mast_demo_") as tmpdir:
        fake_home = Path(tmpdir)
        (fake_home / ".claude").mkdir()
        detected = bootstrap.detect_hosts(fake_home)
        summary = bootstrap.run_bootstrap(
            hosts=detected,
            profile="security",
            home=fake_home,
            dry_run=True,
        )
        print(f"  - Detected hosts: {detected}")
        print(f"  - Dry-run MCP count: {summary['mcp_count']}")
        print(f"  - Host reports: {len(summary['hosts'])}")

    # 3. Tool Registry inspection (kairocut_mcp)
    print("\n[3] MCP Tool Registry Inspection (kairocut_mcp):")
    kairocut_path = ROOT / "mcp_servers" / "kairocut_mcp.py"
    spec = importlib.util.spec_from_file_location("kairocut_mcp", kairocut_path)
    if spec and spec.loader:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        print(f"  - Registered tools ({len(mod.TOOLS)}): {sorted(mod.DISPATCH.keys())}")

    print("\nDemo completed successfully (offline-safe, zero host files modified).")


if __name__ == "__main__":
    main()
