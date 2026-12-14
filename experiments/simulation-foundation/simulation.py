"""Deterministic, dependency-free research primitives. Python 3.10+."""
import hashlib
import json
from collections import deque
from dataclasses import dataclass, replace


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Replay:
    """Record pure state transitions; never execute captured commands."""
    def __init__(self, initial, reducer):
        self.initial = canonical(initial)
        self.state = json.loads(self.initial)
        self.reducer = reducer
        self.events = []

    def append(self, event):
        encoded = canonical(event)
        result = self.reducer(json.loads(canonical(self.state)), json.loads(encoded))
        checksum = digest(result)
        self.state = json.loads(canonical(result))
        self.events.append((encoded, checksum))
        return checksum

    def verify(self):
        state = json.loads(self.initial)
        for event, expected in self.events:
            state = self.reducer(state, json.loads(event))
            if digest(state) != expected:
                return False
        return digest(state) == digest(self.state)


class Atlas:
    """Directed typed graph with evidence references."""
    def __init__(self):
        self.nodes = set()
        self.edges = {}

    def add(self, node):
        if not isinstance(node, str) or not node.strip():
            raise ValueError("invalid node")
        self.nodes.add(node)

    def link(self, source, relation, target, evidence):
        if source not in self.nodes or target not in self.nodes:
            raise ValueError("unknown endpoint")
        if not isinstance(relation, str) or not relation.strip() or not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("relation and evidence required")
        self.edges.setdefault((source, relation, target), set()).add(evidence)

    def reachable(self, source, relation):
        if source not in self.nodes:
            raise ValueError("unknown source")
        seen, queue = {source}, deque([source])
        while queue:
            current = queue.popleft()
            for a, r, b in sorted(self.edges):
                if a == current and r == relation and b not in seen:
                    seen.add(b)
                    queue.append(b)
        return sorted(seen - {source})


@dataclass(frozen=True)
class Resident:
    id: str
    energy: int = 100
    activity: str = "idle"


class Genesis:
    """Fixed-population deterministic daily schedule, not an LLM society."""
    def __init__(self, ids):
        ids = tuple(ids)
        if not ids or any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
            raise ValueError("unique resident IDs required")
        self.residents = tuple(Resident(i) for i in sorted(ids))
        self.hour = 0

    def tick(self):
        hour = self.hour % 24
        updated = []
        for r in self.residents:
            activity = "rest" if hour < 7 or hour >= 22 or r.energy < 20 else "work" if 9 <= hour < 17 else "leisure"
            delta = {"rest": 15, "work": -8, "leisure": -3}[activity]
            updated.append(replace(r, activity=activity, energy=max(0,min(100,r.energy+delta))))
        self.residents = tuple(updated)
        self.hour += 1
        return self.snapshot()

    def snapshot(self):
        return {"hour":self.hour,"residents":[{"id":r.id,"energy":r.energy,"activity":r.activity} for r in self.residents]}


class Canon:
    """Explicit knowledge gates; does not inspect natural-language dialogue."""
    def __init__(self, facts):
        self.facts = dict(facts)
        if any(type(stage) is not int or stage < 0 for stage in self.facts.values()):
            raise ValueError("invalid reveal stage")
        self.known = {}

    def discover(self, actor, fact, stage):
        if type(stage) is not int or stage < 0 or fact not in self.facts or stage < self.facts[fact]:
            return False
        self.known.setdefault(actor, set()).add(fact)
        return True

    def may_reference(self, actor, fact, stage):
        return (type(stage) is int and fact in self.facts and stage >= self.facts[fact]
                and fact in self.known.get(actor, set()))
