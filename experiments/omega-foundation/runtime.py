"""SQLite task queue prototype. No agent execution or remote access."""
import json
import math
import sqlite3
import time
import uuid
from contextlib import contextmanager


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
        if not isinstance(task_id, str) or not task_id or max_attempts < 1:
            raise ValueError("invalid task")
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
            return True

    def claim(self, seconds=60, now=None):
        if seconds <= 0:
            raise ValueError("lease must be positive")
        now = time.time() if now is None else now
        with self.transaction():
            self.db.execute("""UPDATE tasks SET state=CASE WHEN attempts>=max_attempts THEN 'failed'
                            ELSE 'queued' END, token=NULL, lease=NULL
                            WHERE state='running' AND lease<=?""", (now,))
            row = self.db.execute("""SELECT * FROM tasks t WHERE state='queued'
                AND available<=? AND attempts<max_attempts AND NOT EXISTS
                (SELECT 1 FROM dependencies d JOIN tasks p ON p.id=d.dependency
                 WHERE d.task=t.id AND p.state!='done')
                ORDER BY priority DESC, available, id LIMIT 1""", (now,)).fetchone()
            if row is None:
                return None
            token = uuid.uuid4().hex
            self.db.execute("UPDATE tasks SET state='running',token=?,lease=?,attempts=attempts+1 WHERE id=?",
                            (token, now+seconds, row["id"]))
            return {"id": row["id"], "token": token, "payload": json.loads(row["payload"]),
                    "attempt": row["attempts"]+1, "checkpoint": json.loads(row["checkpoint"]) if row["checkpoint"] else None}

    def renew(self, task_id, token, seconds=60, now=None):
        """Extend the current worker's lease without shortening it or reclaiming it."""
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("lease duration must be finite and positive")
        now = time.time() if now is None else now
        deadline = now + seconds
        if not math.isfinite(deadline):
            raise ValueError("lease deadline must be finite")
        self._change(task_id, token, "lease=MAX(lease, ?)", (deadline,), now)

    def checkpoint(self, task_id, token, data, now=None):
        self._change(task_id, token, "checkpoint=?", (json.dumps(data, allow_nan=False),), now)

    def finish(self, task_id, token, evidence, now=None):
        if not isinstance(evidence, dict) or not evidence:
            raise ValueError("nonempty evidence record required")
        self._change(task_id, token, "state='done', evidence=?,token=NULL,lease=NULL",
                     (json.dumps(evidence, allow_nan=False),), now)

    def fail(self, task_id, token, *, delay=0, now=None):
        if delay < 0:
            raise ValueError("negative delay")
        now = time.time() if now is None else now
        self._change(task_id, token, """state=CASE WHEN attempts>=max_attempts THEN 'failed'
                     ELSE 'queued' END,available=?,token=NULL,lease=NULL""", (now+delay,), now)

    def _change(self, task_id, token, clause, values, now):
        now = time.time() if now is None else now
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET "+clause+
                " WHERE id=? AND token=? AND state='running' AND lease>?",
                (*values, task_id, token, now))
            if cursor.rowcount != 1:
                raise ValueError("stale or invalid lease")

    def status(self, task_id):
        row = self.db.execute("SELECT state,attempts FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def close(self):
        self.db.close()
