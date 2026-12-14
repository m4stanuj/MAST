"""Opt-in engineering primitives. Trusted local inputs; no host execution."""
import hashlib
import json
import re
from pathlib import PurePosixPath


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value):
        raise ValueError("invalid identifier")
    return value


def hex_digest(value, length=64):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{%d}" % length, value):
        raise ValueError("invalid digest")
    return value


def relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value or any(ord(c) < 32 for c in value):
        raise ValueError("invalid relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(p in (".", "..", "") for p in value.split("/")):
        raise ValueError("invalid relative path")
    return value


class Spec:
    """Explicit requirements and revision-bound evidence, not an LLM extractor."""
    def __init__(self):
        self._records = {}
        self._evidence = {}

    def add(self, rid, statement, *, supersedes=None, required_tests=()):
        identifier(rid)
        if not isinstance(statement, str) or not statement.strip() or rid in self._records:
            raise ValueError("empty or duplicate requirement")
        if supersedes is not None:
            identifier(supersedes)
            if supersedes not in self.active():
                raise ValueError("only active requirements can be superseded")
        if isinstance(required_tests, (str, bytes)):
            raise ValueError("required tests must be a sequence of IDs")
        required = sorted(set(map(identifier, required_tests)))
        record = {"id": rid, "statement": statement, "supersedes": supersedes,
                  "required_tests": required}
        self._records[rid] = record
        return digest(record)

    def active(self):
        replaced = {r["supersedes"] for r in self._records.values()}
        return sorted(set(self._records) - replaced)

    def record_test(self, rid, revision, commit, code_path, test_id, artifact_sha, passed):
        if rid not in self.active() or revision != digest(self._records[rid]):
            raise ValueError("inactive or stale requirement")
        hex_digest(commit, 40)
        relative_path(code_path)
        identifier(test_id)
        hex_digest(artifact_sha)
        if type(passed) is not bool:
            raise ValueError("passed must be boolean")
        key = (rid, commit, test_id)
        record = {"code": code_path, "artifact": artifact_sha, "passed": passed}
        if key in self._evidence and self._evidence[key] != record:
            raise ValueError("conflicting evidence; use a new test/run identity")
        self._evidence[key] = record

    def report(self, commit):
        hex_digest(commit, 40)
        result = {}
        for rid in self.active():
            tests = {t: v for (r, c, t), v in self._evidence.items() if r == rid and c == commit}
            required = set(self._records[rid]["required_tests"])
            if any(not t["passed"] for t in tests.values()):
                result[rid] = "failed"
            elif not required or not required <= tests.keys():
                result[rid] = "missing"
            else:
                result[rid] = "passed"
        return result


# CONTEXT: metadata-only handoff. No file contents, prompts, or arbitrary notes.
def handoff(commit, task_id, next_task_id, paths, decisions, tests, blockers):
    hex_digest(commit, 40)
    record = {"schema": 1, "commit": commit, "task": identifier(task_id),
              "next_task": identifier(next_task_id), "paths": sorted(set(map(relative_path, paths)))}
    for name, values in (("decisions", decisions), ("tests", tests), ("blockers", blockers)):
        record[name] = sorted(set(map(identifier, values)))
    return {"record": record, "digest": digest(record)}


class Trace:
    """Correlated, hash-linked in-memory metadata events; not an authenticated audit log."""
    def __init__(self):
        self._events = []

    def emit(self, task_id, run_id, kind, outcome):
        identifier(task_id)
        identifier(run_id)
        if kind not in ("start", "delegate", "test", "checkpoint", "finish"):
            raise ValueError("unknown event kind")
        if outcome not in ("pending", "ok", "failed", "blocked"):
            raise ValueError("unknown outcome")
        event = {"seq": len(self._events)+1, "task": task_id, "run": run_id,
                 "kind": kind, "outcome": outcome,
                 "previous": self._events[-1]["hash"] if self._events else "0"*64}
        event["hash"] = digest(event)
        self._events.append(event)
        return dict(event)

    def export(self):
        return [dict(e) for e in self._events]

    @staticmethod
    def verify(events):
        previous = "0"*64
        for seq, event in enumerate(events, 1):
            record = dict(event)
            checksum = record.pop("hash", None)
            if record.get("seq") != seq or record.get("previous") != previous or checksum != digest(record):
                return False
            previous = checksum
        return True
