"""SQLite task queue prototype. No agent execution or remote access."""
import json
import math
import sqlite3
import time
import uuid
from contextlib import contextmanager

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
        now = finite_number(time.time() if now is None else now, "now")
        finite_number(now + delay, "retry time")
        self._change(task_id, token, """state=CASE WHEN attempts>=max_attempts THEN 'failed'
                     ELSE 'queued' END,available=?,token=NULL,lease=NULL""", (now+delay,), now)

    def _change(self, task_id, token, clause, values, now):
        with self.transaction():
            now = finite_number(time.time() if now is None else now, "now")
            cursor = self.db.execute("UPDATE tasks SET "+clause+
                " WHERE id=? AND token=? AND state='running' AND lease>?",
                (*values, task_id, token, now))
            if cursor.rowcount != 1:
                raise ValueError("stale or invalid lease")
            self._propagate_blocked()

    def status(self, task_id):
        row = self.db.execute("SELECT state,attempts FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def close(self):
        self.db.close()
