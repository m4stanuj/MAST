import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from mast_arena import Trial, compare

class PackageTests(unittest.TestCase):
    def trial(self, agent="A", **changes):
        data = dict(suite="S", environment="E", task="T", attempt=1,
                    agent=agent, passed=True, seconds=2,
                    evidence=hashlib.sha256(b"synthetic").hexdigest(), cost=None)
        data.update(changes)
        return Trial(**data)

    def test_matched_trials(self):
        rows = compare([self.trial("A"), self.trial("B", passed=False)])
        self.assertEqual(rows[0]["agent"], "A")
        self.assertEqual(rows[0]["pass_rate"], 1)
        self.assertIsNone(rows[0]["cost_per_success"])

    def test_reject_unmatched_and_duplicates(self):
        for records in ([self.trial(), self.trial("B", task="different")],
                        [self.trial(), self.trial()]):
            with self.assertRaises(ValueError):
                compare(records)

    def test_bad_numbers(self):
        for value in [True, float("nan"), 0, -1]:
            with self.assertRaises(ValueError):
                self.trial(seconds=value)

    def test_cli_installed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trials.json"
            path.write_text(json.dumps([vars(self.trial())]), encoding="utf-8")
            args = [sys.executable, "-m", "mast_arena.cli", str(path)]
            proc = subprocess.run(args, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(proc.stdout)[0]["agent"], "A")
            path.write_text("{}", encoding="utf-8")
            proc = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2)

if __name__ == "__main__":
    unittest.main()
