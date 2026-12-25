import tempfile
import unittest
from pathlib import Path
from bridge_core.task_queue import TaskQueue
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


    def test_heartbeat_and_expiry(self):
        self.q.enqueue("a", {}, available=0)
        a = self.q.claim(seconds=2, now=1)
        self.q.heartbeat("a", a["token"], seconds=10, now=2)
        self.assertIsNone(self.q.claim(now=4))
        with self.assertRaises(ValueError):
            self.q.heartbeat("a", a["token"], now=12)
        b = self.q.claim(now=12)
        self.assertNotEqual(a["token"], b["token"])

    def test_failure_propagation(self):
        self.q.enqueue("a", {}, available=0, max_attempts=1)
        self.q.enqueue("b", {}, deps=["a"], available=0)
        self.q.enqueue("c", {}, deps=["b"], available=0)
        a = self.q.claim(now=1)
        self.q.fail("a", a["token"], now=2)
        self.assertEqual(self.q.status("b")["state"], "blocked")
        self.assertEqual(self.q.status("c")["state"], "blocked")
        self.q.enqueue("d", {}, deps=["c"], available=0)
        self.assertEqual(self.q.status("d")["state"], "blocked")
        self.assertIsNone(self.q.claim(now=3))

    def test_cancel_revokes_lease(self):
        self.q.enqueue("a", {}, available=0)
        self.q.enqueue("b", {}, deps=["a"], available=0)
        a = self.q.claim(now=1)
        self.assertTrue(self.q.cancel("a"))
        self.assertFalse(self.q.cancel("a"))
        self.assertEqual(self.q.status("b")["state"], "blocked")
        with self.assertRaises(ValueError):
            self.q.finish("a", a["token"], {"test":"ok"}, now=2)

    def test_invalid_numeric_inputs(self):
        for bad in (float("nan"), float("inf"), -1, True):
            with self.assertRaises(ValueError):
                self.q.claim(seconds=bad)
            with self.assertRaises(ValueError):
                self.q.enqueue("a", {}, available=bad)
        with self.assertRaises(ValueError):
            self.q.enqueue("a", {}, max_attempts=1.5)

    def test_expired_last_attempt_blocks(self):
        self.q.enqueue("a", {}, available=0, max_attempts=1)
        self.q.enqueue("b", {}, deps=["a"], available=0)
        self.q.claim(seconds=1, now=1)
        self.assertIsNone(self.q.claim(now=2))
        self.assertEqual(self.q.status("a")["state"], "failed")
        self.assertEqual(self.q.status("b")["state"], "blocked")


    def test_restart_and_restore(self):
        from bridge_core.task_queue import recovery_drill
        self.assertEqual(recovery_drill(), {"states": {"done": 1}, "attempts": 2, "expired_leases": 0})

    def test_backup_refuses_overwrite(self):
        with self.assertRaises(FileExistsError):
            self.q.backup(self.path)

    def test_workers_claim_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import closing
        from threading import Barrier

        gate = Barrier(4, timeout=10)
        self.q.enqueue("private-id", {"content": "private"}, available=0)

        def compete(_):
            with closing(TaskQueue(self.path)) as worker:
                gate.wait()
                return worker.claim(now=1)

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(bool(r) for r in pool.map(compete, range(4))), 1)
        self.assertNotIn("private", str(self.q.summary()))
        self.assertEqual(self.q.summary(now=61)["expired_leases"], 1)

    def test_unknown_handler_never_executes(self):
        from bridge_core.task_queue import Worker
        self.q.enqueue("a", {"kind": "unknown"}, max_attempts=1)
        self.assertEqual(Worker(self.q, {}).step(), "failed")

    def test_cancel_during_handler(self):
        from bridge_core.task_queue import Worker
        self.q.enqueue("a", {"kind": "demo"})

        def cancel(payload, previous, save):
            self.q.cancel("a")
            save({"progress": 1})

        self.assertEqual(Worker(self.q, {"demo": cancel}).step(), "revoked")
        self.assertEqual(self.q.status("a")["state"], "cancelled")
