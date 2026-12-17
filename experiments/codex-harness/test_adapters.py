import tempfile
import unittest
from pathlib import Path
from adapters import HOSTS, render, export


class AdapterTests(unittest.TestCase):
    def test_every_host(self):
        for host, directory in HOSTS.items():
            with self.subTest(host=host):
                files = render(host)
                self.assertEqual(len(files), 4)
                self.assertTrue(all(p.startswith(directory + "/mast-") for p in files))
                self.assertTrue(all("Stay within inherited permissions" in c for c in files.values()))

    def test_unbound(self):
        for host in HOSTS:
            self.assertNotIn("gpt-6.3", "".join(render(host).values()))

    def test_codex_effort(self):
        files = render("codex", {"high": {"effort": "high", "model": "test-model"}})
        self.assertIn('model_reasoning_effort = "high"', files[".codex/agents/mast-engineer.toml"])

    def test_claude_effort(self):
        files = render("claude", {"high": {"effort": "high"}})
        self.assertIn('effort: "high"', files[".claude/agents/mast-engineer.md"])

    def test_antigravity(self):
        files = render("antigravity", {"medium": {"model": "flash"}})
        self.assertIn('model: "flash"', files[".agents/agents/mast-worker.md"])

    def test_opencode_variant(self):
        files = render("opencode", {"high": {"model": "provider/model#high"}})
        self.assertIn('model: "provider/model#high"', files[".opencode/agents/mast-engineer.md"])

    def test_invalid(self):
        for host, binding in [("bad", {}), ("codex", {"low": {}}), ("codex", []),
                              ("cursor", {"high": {"effort": "high"}}),
                              ("antigravity", {"high": {"model": "max"}}),
                              ("claude", {"high": {"effort": "ultra"}}),
                              ("gemini", {"medium": {"model": "a\nb"}})]:
            with self.subTest(host=host, binding=binding), self.assertRaises(ValueError):
                render(host, binding)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "new"
            files = export("cursor", dest)
            for relative, content in files.items():
                self.assertEqual((dest / relative).read_text(encoding="utf-8"), content)
            with self.assertRaises(FileExistsError):
                export("cursor", dest)


if __name__ == "__main__":
    unittest.main()
