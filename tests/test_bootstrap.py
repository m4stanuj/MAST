import json
import tempfile
import unittest
from pathlib import Path

import bootstrap


class BootstrapTests(unittest.TestCase):
    def test_detect_hosts_finds_present_host_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude").mkdir()
            (home / ".cursor").mkdir()
            detected = bootstrap.detect_hosts(home)
            self.assertEqual(detected, ["claude", "cursor"])

    def test_dry_run_does_not_write_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            summary = bootstrap.run_bootstrap(["claude", "opencode"], "core", home, dry_run=True)
            self.assertTrue(summary["dry_run"])
            self.assertEqual(summary["mcp_count"], len(bootstrap.resolve_mcps("core")))
            self.assertFalse((home / ".claude.json").exists())
            self.assertFalse((home / ".config" / "opencode" / "opencode.json").exists())
            self.assertFalse((home / ".mast" / ".env").exists())

    def test_all_hosts_and_profiles_merge_without_clobbering(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            claude_cfg = home / ".claude.json"
            claude_cfg.write_text(json.dumps({"mcpServers": {"existing-server": {"command": "node"}}}), encoding="utf-8")

            env_dir = home / ".mast"
            env_dir.mkdir(parents=True)
            (env_dir / ".env").write_text("GROQ_API_KEY=keep-me\n", encoding="utf-8")

            summary = bootstrap.run_bootstrap(["all"], "full", home, dry_run=False)
            self.assertEqual(summary["env_status"], "preserved")
            self.assertEqual((env_dir / ".env").read_text(encoding="utf-8"), "GROQ_API_KEY=keep-me\n")

            merged_claude = json.loads(claude_cfg.read_text(encoding="utf-8"))
            self.assertIn("existing-server", merged_claude["mcpServers"])
            self.assertIn("mast-memory-mcp", merged_claude["mcpServers"])
            self.assertTrue((home / ".claude.json.mast.bak").is_file())

            opencode_cfg = json.loads((home / ".config" / "opencode" / "opencode.json").read_text(encoding="utf-8"))
            self.assertEqual(opencode_cfg["mcp"]["mast-memory-mcp"]["type"], "local")

            codex_toml = (home / ".codex" / "config.toml").read_text(encoding="utf-8")
            self.assertIn("[mcp_servers.mast-memory-mcp]", codex_toml)

            for host_entry in summary["hosts"]:
                self.assertGreater(host_entry["skills_synced"], 0)

    def test_rules_sync_doctor_and_uninstall_preserve_user_servers(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            claude_dir = home / ".claude"
            claude_dir.mkdir(parents=True)
            (claude_dir / "CLAUDE.md").write_text("# user rules\n", encoding="utf-8")
            claude_cfg = home / ".claude.json"
            claude_cfg.write_text(json.dumps({"mcpServers": {"user-mcp": {"command": "node"}}}), encoding="utf-8")

            summary = bootstrap.run_bootstrap(["claude", "codex"], "core", home, dry_run=False, sync_rules=True)
            self.assertTrue((claude_dir / "CLAUDE.md.mast.bak").is_file())
            self.assertIn("MAST Universal Agent Rules", (claude_dir / "CLAUDE.md").read_text(encoding="utf-8"))
            self.assertIsNotNone(summary["hosts"][0]["rules_path"])

            doctor = bootstrap.run_doctor(home)
            self.assertTrue(doctor["healthy"])
            claude_report = next(h for h in doctor["hosts"] if h["host"] == "claude")
            self.assertEqual(claude_report["wired_mast_mcps"], len(bootstrap.resolve_mcps("core")))
            self.assertEqual(claude_report["missing_scripts"], [])

            uninstall = bootstrap.run_uninstall(["claude", "codex"], home, dry_run=False)
            self.assertGreater(len(uninstall["hosts"][0]["servers_removed"]), 0)
            after_claude = json.loads(claude_cfg.read_text(encoding="utf-8"))
            self.assertIn("user-mcp", after_claude["mcpServers"])
            self.assertFalse(any(k.startswith("mast-") for k in after_claude["mcpServers"]))
            after_codex = (home / ".codex" / "config.toml").read_text(encoding="utf-8")
            self.assertNotIn("[mcp_servers.mast-", after_codex)



if __name__ == "__main__":
    unittest.main()
