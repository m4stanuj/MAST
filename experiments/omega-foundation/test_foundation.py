import tempfile
import unittest
from pathlib import Path
from runtime import TaskQueue
from omega import (EventLog, Hypothesis, evaluate_candidate, Society, Dream,
                   apply_dream, performance_report, select_cue, origin_manifest, release_gate)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/"tasks.db"
        self.q = TaskQueue(self.path)

    def tearDown(self):
        self.q.close()
        self.temp.cleanup()

    def test_dependencies(self):
        self.q.enqueue("a", {}, available=0)
        self.q.enqueue("b", {}, deps=["a"], priority=100, available=0)
        a = self.q.claim(now=1)
        self.assertEqual(a["id"], "a")
        self.assertIsNone(self.q.claim(now=2))
        self.q.finish("a", a["token"], {"test":"ok"}, now=2)
        self.assertEqual(self.q.claim(now=3)["id"], "b")

    def test_idempotence(self):
        self.assertTrue(self.q.enqueue("a", {"x":1}))
        self.assertFalse(self.q.enqueue("a", {"x":1}))
        with self.assertRaises(ValueError):
            self.q.enqueue("a", {"x":2})
        with self.assertRaises(ValueError):
            self.q.enqueue("b", {}, deps=["unknown"])

    def test_recovery_and_fencing(self):
        self.q.enqueue("a", {}, available=0)
        old = self.q.claim(seconds=2, now=1)
        self.q.checkpoint("a", old["token"], {"step":1}, now=2)
        other = TaskQueue(self.path)
        try:
            new = other.claim(now=4)
            self.assertEqual(new["checkpoint"], {"step":1})
            with self.assertRaises(ValueError):
                self.q.finish("a", old["token"], {"test":"ok"}, now=4)
            other.finish("a", new["token"], {"test":"ok"}, now=5)
            self.assertEqual(self.q.status("a")["state"], "done")
        finally:
            other.close()

    def test_renewal_preserves_checkpoint_and_fences_stale_worker(self):
        self.q.enqueue("a", {}, available=0)
        worker = self.q.claim(seconds=5, now=1)
        self.q.checkpoint("a", worker["token"], {"step": 1}, now=2)
        self.q.renew("a", worker["token"], seconds=10, now=3)
        self.q.renew("a", worker["token"], seconds=1, now=4)
        other = TaskQueue(self.path)
        try:
            self.assertIsNone(other.claim(now=12))
            replacement = other.claim(now=13)
            self.assertEqual(replacement["attempt"], 2)
            self.assertEqual(replacement["checkpoint"], {"step": 1})
            with self.assertRaisesRegex(ValueError, "stale or invalid lease"):
                self.q.renew("a", worker["token"], now=13)
            with self.assertRaisesRegex(ValueError, "stale or invalid lease"):
                self.q.finish("a", worker["token"], {"verified": True}, now=14)
            other.finish("a", replacement["token"], {"verified": True}, now=14)
            self.assertEqual(self.q.status("a"), {"state": "done", "attempts": 2})
        finally:
            other.close()

    def test_renewal_rejects_invalid_duration(self):
        self.q.enqueue("a", {}, available=0)
        task = self.q.claim(now=1)
        for duration in (0, -1, float("nan"), float("inf")):
            with self.subTest(duration=duration), self.assertRaisesRegex(ValueError, "finite and positive"):
                self.q.renew("a", task["token"], seconds=duration, now=2)

    def test_retry_limit(self):
        self.q.enqueue("a", {}, available=0, max_attempts=2)
        a = self.q.claim(now=1)
        self.q.fail("a", a["token"], delay=5, now=2)
        self.assertIsNone(self.q.claim(now=6))
        b = self.q.claim(now=7)
        self.q.fail("a", b["token"], now=8)
        self.assertEqual(self.q.status("a")["state"], "failed")

    def test_evidence(self):
        self.q.enqueue("a", {}, available=0)
        a = self.q.claim(now=1)
        with self.assertRaises(ValueError):
            self.q.finish("a", a["token"], {}, now=2)


class OmegaTests(unittest.TestCase):
    def test_core(self):
        log = EventLog()
        e = log.emit("observe", {"x":1})
        e["payload"]["x"] = 2
        self.assertEqual(log.replay()[0]["payload"]["x"], 1)
        self.assertEqual(log.emit("next", {})["seq"], 2)

    def test_anomaly(self):
        h = Hypothesis("claim")
        self.assertEqual(h.state, "unresolved")
        h.record("e1", "supports")
        h.record("e2", "contradicts")
        self.assertEqual(h.state, "contested")

    def test_evolution(self):
        self.assertTrue(evaluate_candidate(1, 2, {"regression":True}))
        self.assertFalse(evaluate_candidate(1, 2, {}))
        self.assertFalse(evaluate_candidate(1, 2, {"regression":False}))

    def test_social(self):
        s = Society(["a","b"])
        self.assertEqual(s.adjust("a","b",200),100)
        self.assertEqual(s.adjust("b","a",-5),-5)

    def test_dream(self):
        state = {"invented":False}
        dream = Dream(state)
        dream.state["invented"] = True
        self.assertFalse(state["invented"])
        proposal = dream.proposal("invented",True)
        with self.assertRaises(ValueError):
            apply_dream(state, proposal, {"invented"})
        self.assertTrue(apply_dream(state, proposal, {"invented"}, True)["invented"])
        with self.assertRaises(ValueError):
            apply_dream({"invented":True}, proposal, {"invented"}, True)

    def test_optimizer(self):
        self.assertEqual(performance_report([10]*19+[50], 4000)["p95_ms"],10)
        self.assertFalse(performance_report([50], 5000)["vram_pass"])

    def test_cinematics(self):
        cues = [{"id":"a","eligible":True,"priority":2,"cooldown":5},
                {"id":"b","eligible":True,"priority":1,"cooldown":0}]
        self.assertEqual(select_cue(cues, 3, {"a":1}),"b")
        self.assertEqual(select_cue(cues, 6, {"a":1}),"a")

    def test_origin(self):
        m = origin_manifest([{"id":"1","title":"demo","version":"1","source":"public",
                             "approved":True,"public":True,"private":"do not export"},
                            {"public":False,"approved":True}])
        self.assertEqual(len(m["entries"]),1)
        self.assertNotIn("private",m["entries"][0])

    def test_qa(self):
        self.assertFalse(release_gate([],{}))
        self.assertFalse(release_gate(["build"],{"build":{"passed":True}}))
        self.assertTrue(release_gate(["build"],{"build":{"passed":True,"evidence":"log"}}))


if __name__ == "__main__":
    unittest.main()
