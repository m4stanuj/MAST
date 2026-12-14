"""Comparable benchmark evidence; no execution or inferred scores."""
from dataclasses import dataclass
import math
import re
from collections import defaultdict
from statistics import mean, median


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


def compare(trials):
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
