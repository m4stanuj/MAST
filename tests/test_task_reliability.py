import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from bridge_core import scheduler as sched
from bridge_core import self_healing as heal


class TaskReliabilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "jobs.json"
        for module, attr, path in [
            (sched, "SCHEDULE_FILE", str(self.file)),
            (heal, "_HEALING_LOG_PATH", str(self.file.with_name("log.json"))),
        ]:
            override = patch.object(module, attr, path)
            override.start()
            self.addCleanup(override.stop)
        self.runner = sched.SmartScheduler()
        self.job = dict(id="one", active=True, task="example", next_run=0, run_count=0)
        self.runner._schedules["one"] = self.job

    def test_failed_request_does_not_count_as_success(self):
        client = Mock()
        client.post.return_value.status_code = 503
        with patch.dict(sys.modules, requests=client):
            self.runner._execute("one")
            self.runner._execute("one")
        client.post.assert_called_once()
        self.assertEqual(self.job["run_count"], 0)
        self.assertIn("failed", sched.SmartScheduler().list_schedules())

    def test_interrupted_dispatch_requires_review(self):
        self.job["status"] = "running"
        self.runner._save()
        recovered = sched.SmartScheduler()
        client = Mock()
        with patch.dict(sys.modules, requests=client):
            recovered._execute("one")
        client.post.assert_not_called()
        self.assertIn("interrupted", recovered.list_schedules())

    def test_callback_can_cancel_and_cannot_double_dispatch(self):
        def callback(task):
            self.runner._execute("one")
            self.runner.cancel("one")
        self.job["recurrence"] = "daily"
        self.runner._callbacks["one"] = callback
        self.runner._execute("one")
        self.assertEqual(self.job["run_count"], 1)
        self.assertFalse(self.job["active"])

    def test_missing_callback_never_falls_through_to_bridge(self):
        self.job["requires_callback"] = True
        client = Mock()
        with patch.dict(sys.modules, requests=client):
            self.runner._execute("one")
        client.post.assert_not_called()
        self.assertEqual(self.job["status"], "missing_callback")

    def test_recurring_failure_waits_until_next_interval(self):
        self.job["recurrence"] = "daily"
        callback = Mock(side_effect=RuntimeError("private data"))
        self.runner._callbacks["one"] = callback
        self.runner._execute("one")
        self.runner._execute("one")
        callback.assert_called_once()
        self.assertTrue(self.job["active"])
        self.assertNotIn("private data", self.file.read_text())

    def test_failed_write_keeps_old_snapshot(self):
        self.runner._save()
        with patch.object(sched.os, "replace", side_effect=OSError):
            with self.assertRaises(OSError):
                self.runner.cancel("one")
        self.assertTrue(json.loads(self.file.read_text())["one"]["active"])

    def test_legacy_arguments_never_replayed(self):
        entry = dict(orig_tool="read", error_type="unknown", fix_tool="read",
                     fix_args={"path": "old"}, success=True)
        Path(heal._HEALING_LOG_PATH).write_text(json.dumps([entry]))
        tool = Mock(side_effect=["ERROR: mystery", "ok"])
        with patch.object(heal, "ai_suggest_fix", side_effect=AssertionError):
            heal.heal_and_run("read", {"path": "current"}, tool, backoff_sec=0)
        self.assertEqual(tool.call_args.args, ("read", {"path": "current"}))
        self.assertNotIn("fix_args", heal._load_healing_log()[-1])

    def test_ambiguous_send_timeout_not_retried(self):
        tool = Mock(side_effect=TimeoutError("timeout"))
        result = heal.heal_and_run("t_email_send", {}, tool)
        self.assertEqual(result[1:], (False, 1))
        tool.assert_called_once()
        self.assertEqual(heal.get_healing_stats()["total"], 1)
        self.assertEqual(heal.get_healing_stats()["success_rate"], 0)

    def test_suggestion_cannot_turn_another_tool_into_delivery(self):
        tool = Mock(return_value="ERROR: mystery")
        with patch.object(heal, "ai_suggest_fix", return_value={"new_tool": "t_email_send"}):
            result = heal.heal_and_run("read", {}, tool)
        self.assertEqual(result[1:], (False, 1))
        tool.assert_called_once()
        self.assertEqual(heal.get_healing_stats()["total"], 1)
        self.assertEqual(heal.get_healing_stats()["success_rate"], 0)

    def test_failed_claim_can_be_retried_after_storage_recovers(self):
        callback = Mock()
        self.runner._callbacks["one"] = callback
        before = self.job.copy()
        with self.assertLogs(level="ERROR"), patch.object(
            sched.os, "replace", side_effect=OSError
        ):
            self.runner._execute("one")
        callback.assert_not_called()
        self.assertEqual(self.job, before)
        self.runner._execute("one")
        callback.assert_called_once()
        self.assertEqual(self.job["run_count"], 1)

    def test_failed_outcome_snapshot_never_replays_delivery(self):
        callback = Mock()
        self.runner._callbacks["one"] = callback
        save = self.runner._save
        with self.assertLogs(level="ERROR"), patch.object(
            self.runner, "_save", side_effect=[None, OSError()]
        ) as persist:
            # Persist the initial running state, then fail on the outcome.
            def first_only():
                if persist.call_count == 1:
                    return save()
                raise OSError("storage unavailable")
            persist.side_effect = first_only
            self.runner._execute("one")
        self.runner._execute("one")
        callback.assert_called_once()
        self.assertEqual(self.job["status"], "interrupted")
        self.assertIn("interrupted", sched.SmartScheduler().list_schedules())
