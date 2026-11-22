import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mcp_servers.mcp_doctor import audit_config, inspect_file, parse_jsonc


ROOT = Path(__file__).resolve().parents[1]
DOCTOR = ROOT / "mcp_servers" / "mcp_doctor.py"


class DoctorTests(unittest.TestCase):
    def test_jsonc_preserves_urls_and_windows_paths(self):
        contents = r'''{
            // A comment above a URL
            "url": "https://example.test/with/*literal*/",
            "command": ["C:\\Tools\\python.exe", /* local file */ "fixture.py",],
        }'''
        self.assertEqual(parse_jsonc(contents), {
            "url": "https://example.test/with/*literal*/",
            "command": [r"C:\Tools\python.exe", "fixture.py"],
        })

    def test_reports_legacy_entries_without_modifying_input(self):
        document = {
            "mcp": {
                "from-mast": {"type": "local", "command": ["python", r"E:\MAST\shell_mcp.py"]},
                "mesh": {"type": "remote", "url": "http://[::1]:8000/mcp/sse"},
                "disabled": {"enabled": False, "command": ["python", "file_mcp.py"]},
            },
            "providers": {},
        }
        initial = json.dumps(document)
        self.assertEqual(
            {issue["code"] for issue in audit_config(document)},
            {"retired-launcher", "retired-mesh", "legacy-provider-field"},
        )
        self.assertEqual(json.dumps(document), initial)

    def test_invalid_config_status_and_no_echo(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.jsonc"
            initial = b'{"credentials":"fake-test-secret","mcp":[,]}'
            path.write_bytes(initial)
            result = subprocess.run(
                [sys.executable, str(DOCTOR), "--config", str(path), "--json"],
                capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)[0]["findings"][0]["code"], "invalid-json")
            self.assertNotIn("fake-test-secret", result.stdout + result.stderr)
            self.assertEqual(path.read_bytes(), initial)

    def test_rejects_old_active_modes(self):
        for flag in ("--fix", "--test"):
            with self.subTest(flag=flag):
                result = subprocess.run([sys.executable, str(DOCTOR), flag], capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 2)

    def test_fresh_entry_points_never_register_servers(self):
        for name, key in (
            ("config/opencode.json", "mcp"),
            (".claude-plugin/.mcp.json", "mcpServers"),
            ("plugin/.mcp.json", "mcpServers"),
        ):
            with self.subTest(name=name):
                self.assertEqual(json.loads((ROOT / name).read_text(encoding="utf-8"))[key], {})

    def test_unknown_root_shape_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "array.json"
            path.write_text("[]", encoding="utf-8")
            self.assertEqual(inspect_file(path)[0]["code"], "object-required")

    def test_invalid_transport_type_is_reported(self):
        invalid = {"mcpServers": {"fixture": {"type": [], "command": "python"}}}
        self.assertEqual(audit_config(invalid)[0]["code"], "invalid-entry")
