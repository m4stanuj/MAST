"""Comparable benchmark evidence; no execution or inferred scores."""
from dataclasses import dataclass
import math
import hashlib
import re
from collections import defaultdict
from statistics import mean, median
from pathlib import Path


def valid_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value))


@dataclass(frozen=True)
class Trial:
    suite: str
    environment: str
    task: str
    attempt: int
    agent: str
    passed: bool
    seconds: float
    evidence: str
    cost: float | None = None

    def __post_init__(self):
        for value in (self.suite, self.environment, self.task, self.agent):
            if not valid_id(value):
                raise ValueError("invalid identifier")
        if type(self.attempt) is not int or self.attempt < 1 or type(self.passed) is not bool:
            raise ValueError("invalid attempt or result")
        if type(self.seconds) not in (int, float) or not math.isfinite(self.seconds) or self.seconds <= 0:
            raise ValueError("positive elapsed time required")
        if not isinstance(self.evidence, str) or not re.fullmatch(r"[0-9a-f]{64}", self.evidence):
            raise ValueError("SHA256 evidence reference required")
        if self.cost is not None and (type(self.cost) not in (int, float) or not math.isfinite(self.cost) or self.cost < 0):
            raise ValueError("invalid cost")


def verify_evidence(trials, directory):
    """Verify content-addressed local artifacts in a trusted directory.
    This establishes byte integrity, not the truth of submitted outcomes.
    """
    root = Path(directory).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("evidence directory required")
    for expected in sorted({t.evidence for t in trials}):
        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("invalid evidence digest")
        path = root / expected
        if path.is_symlink() or not path.is_file() or path.resolve().parent != root:
            raise ValueError("missing or unsafe evidence: " + expected)
        checksum = hashlib.sha256()
        with path.open("rb") as handle:
            size = 0
            for chunk in iter(lambda: handle.read(65536), b""):
                size += len(chunk)
                if size > 16 * 1024 * 1024:
                    raise ValueError("evidence exceeds 16 MiB limit")
                checksum.update(chunk)
        if checksum.hexdigest() != expected:
            raise ValueError("evidence digest mismatch: " + expected)


def compare(trials, *, expected_agents=None, expected_cases=None):
    """Only rank agents against the same task/attempt matrix and suite/environment.
    Cost values, if supplied, must use one caller-defined currency.
    """
    trials = list(trials)
    if not trials:
        raise ValueError("no trials")
    if len({(t.suite, t.environment) for t in trials}) != 1:
        raise ValueError("mixed suite or environment")
    groups = defaultdict(dict)
    for t in trials:
        key = (t.task, t.attempt)
        if key in groups[t.agent]:
            raise ValueError("duplicate trial")
        groups[t.agent][key] = t
    matrices = {frozenset(g) for g in groups.values()}
    if len(matrices) != 1:
        raise ValueError("incomparable task coverage")
    if expected_agents is not None:
        agents = tuple(expected_agents)
        if not agents or len(set(agents)) != len(agents) or not all(valid_id(x) for x in agents):
            raise ValueError("invalid planned agent set")
        if set(groups) != set(agents):
            raise ValueError("planned agent coverage mismatch")
    if expected_cases is not None:
        cases = tuple(tuple(x) for x in expected_cases)
        if not cases or any(len(c) != 2 or not valid_id(c[0]) or type(c[1]) is not int or c[1] < 1 for c in cases):
            raise ValueError("invalid planned task/attempt set")
        if len(set(cases)) != len(cases) or next(iter(matrices)) != frozenset(cases):
            raise ValueError("planned task coverage mismatch")
    result = []
    for agent, records in groups.items():
        rows = list(records.values())
        successful = [t for t in rows if t.passed]
        costs = [t.cost for t in rows]
        result.append({
            "agent": agent, "trials": len(rows), "successes": len(successful),
            "pass_rate": mean(t.passed for t in rows),
            "median_seconds_all": median(t.seconds for t in rows),
            "median_seconds_success": median(t.seconds for t in successful) if successful else None,
            "cost_per_success": sum(costs)/len(successful)
                if successful and all(c is not None for c in costs) else None,
        })
    return sorted(result, key=lambda r: (-r["pass_rate"], r["median_seconds_all"], r["agent"]))
