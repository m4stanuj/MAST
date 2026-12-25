import unittest
from engineering import Spec, Trace, handoff, relative_path

COMMIT = "a"*40
ARTIFACT = "b"*64


class SpecTests(unittest.TestCase):
    def test_revision_and_supersession(self):
        spec = Spec()
        old = spec.add("R1", "old")
        new = spec.add("R2", "new", supersedes="R1", required_tests=["T1"])
        self.assertEqual(spec.report(COMMIT), {"R2": "missing"})
        with self.assertRaises(ValueError):
            spec.record_test("R1", old, COMMIT, "a.py", "T1", ARTIFACT, True)
        with self.assertRaises(ValueError):
            spec.record_test("R2", old, COMMIT, "a.py", "T1", ARTIFACT, True)
        spec.record_test("R2", new, COMMIT, "a.py", "T1", ARTIFACT, True)
        self.assertEqual(spec.report(COMMIT), {"R2": "passed"})
        self.assertEqual(spec.report("c"*40), {"R2": "missing"})

    def test_failed_evidence(self):
        spec = Spec()
        rev = spec.add("R1", "test me")
        spec.record_test("R1", rev, COMMIT, "src/a.py", "T1", ARTIFACT, True)
        spec.record_test("R1", rev, COMMIT, "src/a.py", "T2", ARTIFACT, False)
        self.assertEqual(spec.report(COMMIT), {"R1": "failed"})

    def test_invalid(self):
        spec = Spec()
        spec.add("R1", "ok")
        for args in [("R1", "duplicate"), ("bad id", "ok"), ("R2", " ")]:
            with self.assertRaises(ValueError):
                spec.add(*args)
        with self.assertRaises(ValueError):
            spec.add("R3", "ok", supersedes="absent")


    def test_required_coverage(self):
        spec = Spec()
        rev = spec.add("R1", "two checks", required_tests=["T1", "T2"])
        spec.record_test("R1", rev, COMMIT, "a.py", "T1", ARTIFACT, True)
        self.assertEqual(spec.report(COMMIT), {"R1":"missing"})
        spec.record_test("R1", rev, COMMIT, "a.py", "T2", ARTIFACT, True)
        self.assertEqual(spec.report(COMMIT), {"R1":"passed"})

    def test_undeclared_coverage_never_passes(self):
        spec = Spec()
        rev = spec.add("R1", "undeclared coverage")
        spec.record_test("R1", rev, COMMIT, "a.py", "T1", ARTIFACT, True)
        self.assertEqual(spec.report(COMMIT), {"R1":"missing"})

    def test_conflicting_evidence(self):
        spec = Spec()
        rev = spec.add("R1", "test", required_tests=["T1"])
        spec.record_test("R1", rev, COMMIT, "a.py", "T1", ARTIFACT, False)
        with self.assertRaises(ValueError):
            spec.record_test("R1", rev, COMMIT, "a.py", "T1", ARTIFACT, True)
        self.assertEqual(spec.report(COMMIT), {"R1":"failed"})


class ContextTests(unittest.TestCase):
    def test_deterministic(self):
        a = handoff(COMMIT, "T1", "T2", ["b.py", "a.py"], ["D1"], ["T1"], [])
        b = handoff(COMMIT, "T1", "T2", ["a.py", "b.py", "a.py"], ["D1"], ["T1"], [])
        self.assertEqual(a, b)
        self.assertEqual(a["record"]["paths"], ["a.py", "b.py"])

    def test_path_traversal(self):
        for path in ("../secret", "/etc/passwd", "C:/private", "a/../b", "a\\b", "a//b"):
            with self.assertRaises(ValueError):
                relative_path(path)

    def test_no_free_text(self):
        with self.assertRaises(ValueError):
            handoff(COMMIT, "T1", "T2", [], ["raw secret note"], [], [])


class TraceTests(unittest.TestCase):
    def test_chain(self):
        trace = Trace()
        event = trace.emit("T1", "run1", "start", "pending")
        event["outcome"] = "failed"
        trace.emit("T1", "run1", "finish", "ok")
        self.assertTrue(Trace.verify(trace.export()))
        self.assertEqual(trace.export()[0]["outcome"], "pending")

    def test_mutation(self):
        trace = Trace()
        trace.emit("T1", "run1", "start", "pending")
        trace.emit("T1", "run1", "finish", "ok")
        events = trace.export()
        events[0]["outcome"] = "failed"
        self.assertFalse(Trace.verify(events))
        self.assertFalse(Trace.verify(trace.export()[1:]))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Trace().emit("T1", "run1", "secret data", "ok")


if __name__ == "__main__":
    unittest.main()
