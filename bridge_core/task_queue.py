"""Durable local task queue derived from MAST PR #5. One connection per worker."""
import json
import math
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager

def finite_number(value, name, minimum=0, strict=False):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum or (strict and value == minimum):
        raise ValueError("invalid " + name)
    return value


class TaskQueue:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
          id TEXT PRIMARY KEY, payload TEXT NOT NULL, priority INTEGER NOT NULL,
          state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
          max_attempts INTEGER NOT NULL, available REAL NOT NULL,
          token TEXT, lease REAL, checkpoint TEXT, evidence TEXT
        );
        CREATE TABLE IF NOT EXISTS dependencies (
          task TEXT REFERENCES tasks(id), dependency TEXT REFERENCES tasks(id),
          PRIMARY KEY(task, dependency)
        );
        CREATE INDEX IF NOT EXISTS tasks_ready ON tasks(state,available);
        CREATE INDEX IF NOT EXISTS tasks_lease ON tasks(state,lease);
        CREATE INDEX IF NOT EXISTS dependency_parents ON dependencies(dependency);
        """)

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def enqueue(self, task_id, payload, *, deps=(), priority=0,
                max_attempts=3, available=None):
        if (not isinstance(task_id, str) or not task_id or type(max_attempts) is not int
                or max_attempts < 1 or type(priority) is not int):
            raise ValueError("invalid task")
        if available is not None:
            finite_number(available, "available")
        if isinstance(deps, (str, bytes)):
            raise ValueError("dependencies must be an iterable of IDs")
        deps = tuple(deps)
        if any(not isinstance(d, str) or not d for d in deps):
            raise ValueError("invalid dependency")
        deps = tuple(sorted(set(deps)))
        encoded = json.dumps(payload, sort_keys=True, allow_nan=False)
        with self.transaction():
            existing = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if existing:
                previous = tuple(r[0] for r in self.db.execute(
                    "SELECT dependency FROM dependencies WHERE task=? ORDER BY dependency", (task_id,)))
                if (existing["payload"], existing["priority"], existing["max_attempts"], previous) != (encoded, priority, max_attempts, deps):
                    raise ValueError("conflicting task id")
                return False
            for dep in deps:
                if not self.db.execute("SELECT 1 FROM tasks WHERE id=?", (dep,)).fetchone():
                    raise ValueError("unknown dependency")
            self.db.execute("INSERT INTO tasks(id,payload,priority,max_attempts,available) VALUES(?,?,?,?,?)",
                            (task_id, encoded, priority, max_attempts, time.time() if available is None else available))
            self.db.executemany("INSERT INTO dependencies VALUES(?,?)", [(task_id, d) for d in deps])
            self._propagate_blocked()
            return True

    def _propagate_blocked(self):
        # Only within the caller's write transaction. Repeat to fixed point for a DAG.
        while self.db.execute("""UPDATE tasks SET state='blocked'
            WHERE state='queued' AND EXISTS
            (SELECT 1 FROM dependencies d JOIN tasks p ON p.id=d.dependency
             WHERE d.task=tasks.id AND p.state IN ('failed','cancelled','blocked'))""").rowcount:
            pass

    def claim(self, seconds=60, now=None):
        finite_number(seconds, "lease", strict=True)
        with self.transaction():
            now = finite_number(time.time() if now is None else now, "now")
            deadline = finite_number(now + seconds, "deadline")
            self.db.execute("""UPDATE tasks SET state=CASE WHEN attempts>=max_attempts THEN 'failed'
                            ELSE 'queued' END, token=NULL, lease=NULL
                            WHERE state='running' AND lease<=?""", (now,))
            self._propagate_blocked()
            row = self.db.execute("""SELECT * FROM tasks t WHERE state='queued'
                AND available<=? AND attempts<max_attempts AND NOT EXISTS
                (SELECT 1 FROM dependencies d JOIN tasks p ON p.id=d.dependency
                 WHERE d.task=t.id AND p.state!='done')
                ORDER BY priority DESC, available, id LIMIT 1""", (now,)).fetchone()
            if row is None:
                return None
            token = uuid.uuid4().hex
            self.db.execute("UPDATE tasks SET state='running',token=?,lease=?,attempts=attempts+1 WHERE id=?",
                            (token, deadline, row["id"]))
            return {"id": row["id"], "token": token, "payload": json.loads(row["payload"]),
                    "attempt": row["attempts"]+1, "checkpoint": json.loads(row["checkpoint"]) if row["checkpoint"] else None}

    def heartbeat(self, task_id, token, seconds=60, now=None):
        """Extend a currently valid lease; never revive expired ownership."""
        finite_number(seconds, "lease", strict=True)
        with self.transaction():
            now = finite_number(time.time() if now is None else now, "now")
            deadline = finite_number(now + seconds, "deadline")
            cursor = self.db.execute("""UPDATE tasks SET lease=MAX(lease,?)
                WHERE id=? AND token=? AND state='running' AND lease>?""",
                (deadline, task_id, token, now))
            if cursor.rowcount != 1:
                raise ValueError("stale or invalid lease")

    def cancel(self, task_id):
        """Trusted local operator action; revokes DB ownership, not external effects."""
        with self.transaction():
            cursor = self.db.execute("""UPDATE tasks SET state='cancelled',token=NULL,lease=NULL
                WHERE id=? AND state IN ('queued','running','blocked')""", (task_id,))
            self._propagate_blocked()
            return cursor.rowcount == 1

    def checkpoint(self, task_id, token, data, now=None):
        self._change(task_id, token, "checkpoint=?", (json.dumps(data, allow_nan=False),), now)

    def finish(self, task_id, token, evidence, now=None):
        if not isinstance(evidence, dict) or not evidence:
            raise ValueError("nonempty evidence record required")
        self._change(task_id, token, "state='done', evidence=?,token=NULL,lease=NULL",
                     (json.dumps(evidence, allow_nan=False),), now)

    def fail(self, task_id, token, *, delay=0, now=None):
        finite_number(delay, "delay")

        self._change(task_id, token, """state=CASE WHEN attempts>=max_attempts THEN 'failed'
                     ELSE 'queued' END,available=?,token=NULL,lease=NULL""", (delay,), now, retry=True)

    def _change(self, task_id, token, clause, values, now, retry=False):
        with self.transaction():
            now = finite_number(time.time() if now is None else now, "now")
            if retry:
                values = (finite_number(now + values[0], "retry time"),)
            cursor = self.db.execute("UPDATE tasks SET "+clause+
                " WHERE id=? AND token=? AND state='running' AND lease>?",
                (*values, task_id, token, now))
            if cursor.rowcount != 1:
                raise ValueError("stale or invalid lease")
            self._propagate_blocked()

    def status(self, task_id):
        row = self.db.execute("SELECT state,attempts FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def summary(self, now=None):
        """Single snapshot without task IDs, payloads, checkpoints or evidence."""
        now = finite_number(time.time() if now is None else now, "now")
        return self._summary(self.db, now)

    @staticmethod
    def _summary(connection, now):
        rows = connection.execute("""
            SELECT state, COUNT(*) AS total, SUM(attempts) AS attempts,
                   SUM(CASE WHEN state='running' AND lease<=? THEN 1 ELSE 0 END) AS stale
            FROM tasks GROUP BY state ORDER BY state
        """, (now,)).fetchall()
        return {"states": {row["state"]: row["total"] for row in rows},
                "attempts": sum(row["attempts"] for row in rows),
                "expired_leases": sum(row["stale"] for row in rows)}

    def backup(self, destination):
        """Back up SQLite including WAL contents to a new local file."""
        import os
        target = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(target)
        try:
            with closing(sqlite3.connect(destination)) as out:
                self.db.backup(out)
                if out.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise RuntimeError("backup integrity check failed")
        except BaseException:
            os.unlink(destination)
            raise

    def close(self):
        self.db.close()


class Worker:
    """Cooperative, single-step execution for local idempotent handlers."""

    def __init__(self, queue, handlers, lease_seconds=60):
        self.queue = queue
        self.handlers = dict(handlers)
        self.lease = finite_number(lease_seconds, "lease", strict=True)

    def step(self):
        job = self.queue.claim(seconds=self.lease)
        if job is None:
            return "idle"
        owner = (job["id"], job["token"])

        def checkpoint(data):
            self.queue.heartbeat(*owner, seconds=self.lease)
            self.queue.checkpoint(*owner, data)

        try:
            payload = job["payload"]
            handler = self.handlers[payload["kind"]]
            result = handler(payload, job["checkpoint"], checkpoint)
            self.queue.finish(*owner, result)
            return "done"
        except Exception:
            # No payloads or exception text in diagnostics. Only owners can retry.
            try:
                self.queue.fail(*owner, delay=2 ** min(job["attempt"] - 1, 8))
            except ValueError:
                return "revoked"
            return self.queue.status(job["id"])["state"]


def recovery_drill():
    """Exercise recovery and backup in an isolated synthetic database."""
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "demo.db"
        snapshot = Path(folder) / "snapshot.db"
        with closing(TaskQueue(path)) as queue:
            queue.enqueue("demo", {"kind": "count"}, available=0)
            first = queue.claim(seconds=2, now=1)
            queue.checkpoint("demo", first["token"], {"count": 3}, now=2)
        with closing(TaskQueue(path)) as queue:
            def count(payload, previous, save):
                if previous != {"count": 3}:
                    raise ValueError("checkpoint missing")
                save({"count": 4})
                return {"count": 4}

            if Worker(queue, {"count": count}).step() != "done":
                raise RuntimeError("recovery failed")
            queue.backup(snapshot)
        with closing(TaskQueue(snapshot)) as restored:
            if restored.status("demo") != {"state": "done", "attempts": 2}:
                raise RuntimeError("backup verification failed")
            return restored.summary()


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--drill", action="store_true")
    action.add_argument("--status", type=Path)
    options = parser.parse_args()
    if options.drill:
        print(json.dumps(recovery_drill()))
    else:
        with closing(sqlite3.connect(options.status.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            print(json.dumps(TaskQueue._summary(db, time.time())))
