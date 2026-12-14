import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from mast_arena import Trial, compare, verify_evidence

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

    def test_expected_matrix(self):
        records = [self.trial("A"), self.trial("B")]
        self.assertEqual(len(compare(records, expected_agents=["A","B"], expected_cases=[["T",1]])), 2)
        with self.assertRaises(ValueError):
            compare(records, expected_agents=["A","B","C"])
        with self.assertRaises(ValueError):
            compare(records, expected_cases=[["T",1],["T",2]])
        with self.assertRaises(ValueError):
            compare(records, expected_cases=[["T",1],["T",1]])

    def test_evidence_integrity(self):
        trial = self.trial()
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / trial.evidence
            with self.assertRaises(ValueError):
                verify_evidence([trial], directory)
            artifact.write_bytes(b"synthetic")
            verify_evidence([trial], directory)
            artifact.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify_evidence([trial], directory)

    def test_cli_plan_and_evidence(self):
        trial = self.trial()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            records = root / "trials.json"
            plan = root / "plan.json"
            records.write_text(json.dumps([vars(trial)]), encoding="utf-8")
            plan.write_text(json.dumps({"agents":["A"],"cases":[["T",1]]}), encoding="utf-8")
            (root / trial.evidence).write_bytes(b"synthetic")
            args = [sys.executable, "-m", "mast_arena.cli", str(records),
                    "--plan", str(plan), "--evidence-dir", directory]
            proc = subprocess.run(args, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(proc.stdout)[0]["agent"],"A")
            plan.write_text(json.dumps({"agents":["A","B"],"cases":[["T",1]]}), encoding="utf-8")
            self.assertEqual(subprocess.run(args, capture_output=True).returncode,2)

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
