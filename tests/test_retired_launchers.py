import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RetiredLauncherTests(unittest.TestCase):
    def test_legacy_launchers_exit_before_taking_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, arguments in (
                ("shell_mcp", []),
                ("file_mcp", []),
                ("file_mcp", ["--install"]),
            ):
                with self.subTest(name=name, arguments=arguments):
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "mcp_servers" / f"{name}.py"), *arguments],
                        cwd=directory,
                        input="",
                        capture_output=True,
                        text=True,
                        timeout=5,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("is retired", result.stderr)
                    self.assertEqual(result.stdout, "")
            self.assertEqual(list(Path(directory).iterdir()), [])
