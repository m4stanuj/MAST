"""Engine-independent, deterministic research primitives, not a game engine."""
from dataclasses import dataclass, field
import hashlib
import json
import math


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


# OMEGA Core: immutable-by-serialization, ordered in-memory event log.
class EventLog:
    def __init__(self):
        self._events = []

    def emit(self, kind, payload):
        if not isinstance(kind, str) or not kind:
            raise ValueError("event kind required")
        event = {"seq": len(self._events)+1, "kind": kind, "payload": payload}
        event["hash"] = digest(event)
        self._events.append(canonical(event))
        return json.loads(self._events[-1])

    def replay(self):
        return [json.loads(e) for e in self._events]


# Anomaly: distinguish observations from hypotheses and evidence decisions.
@dataclass
class Hypothesis:
    claim: str
    evidence: dict = field(default_factory=dict)

    def record(self, event_id, outcome):
        if not event_id or outcome not in ("supports", "contradicts", "inconclusive"):
            raise ValueError("invalid evidence")
        if event_id in self.evidence and self.evidence[event_id] != outcome:
            raise ValueError("conflicting evidence")
        self.evidence[event_id] = outcome

    @property
    def state(self):
        values = self.evidence.values()
        if "contradicts" in values:
            return "contested"
        return "supported" if "supports" in values else "unresolved"


# Evolution: explicit offline candidate gate; no self-modifying execution.
def evaluate_candidate(baseline, candidate, checks):
    if not all(math.isfinite(x) for x in (baseline, candidate)):
        raise ValueError("finite metrics required")
    return bool(checks) and all(x is True for x in checks.values()) and candidate > baseline


# Social: bounded directed relationship changes, separate from real user data.
class Society:
    def __init__(self, residents):
        self.residents = frozenset(residents)
        self._ties = {}

    def adjust(self, source, target, delta):
        if source == target or source not in self.residents or target not in self.residents:
            raise ValueError("invalid residents")
        if type(delta) is not int:
            raise ValueError("integer delta required")
        key = (source, target)
        self._ties[key] = max(-100, min(100, self._ties.get(key, 0)+delta))
        return self._ties[key]


# ONEIRIC: isolated fictional sandbox with explicit validated outcome.
class Dream:
    def __init__(self, waking_state):
        self._source = digest(waking_state)
        self.state = json.loads(canonical(waking_state))

    def proposal(self, key, value):
        return {"source": self._source, "key": key, "value": json.loads(canonical(value))}


def apply_dream(waking, proposal, allowed_keys, approved=False):
    if not approved or proposal["source"] != digest(waking) or proposal["key"] not in allowed_keys:
        raise ValueError("unapproved or stale dream proposal")
    result = json.loads(canonical(waking))
    result[proposal["key"]] = json.loads(canonical(proposal["value"]))
    return result


# Optimizer: measured frame/VRAM budget report, no driver modification.
def performance_report(frame_ms, vram_mb, *, frame_budget=16.67, vram_budget=4096):
    if not frame_ms or not all(math.isfinite(x) and x>0 for x in frame_ms):
        raise ValueError("positive measured frame times required")
    if not all(math.isfinite(x) and x>0 for x in (frame_budget, vram_budget)) or not math.isfinite(vram_mb) or vram_mb<0:
        raise ValueError("invalid budget or VRAM")
    ordered = sorted(frame_ms)
    p95 = ordered[math.ceil(.95*len(ordered))-1]
    return {"p95_ms": p95, "mean_fps": 1000/(sum(ordered)/len(ordered)),
            "frame_pass": p95<=frame_budget, "vram_pass": vram_mb<=vram_budget}


# Cinematics: deterministic priority, stable tie-break and cooldown.
def select_cue(cues, tick, last_played):
    eligible = [c for c in cues if c["eligible"] and
                (c["id"] not in last_played or tick-last_played[c["id"]]>=c["cooldown"])]
    return min(eligible, key=lambda c: (-c["priority"], c["id"]))["id"] if eligible else None


# Origin: export public, approved, versioned attributions only.
def origin_manifest(entries):
    public = []
    for entry in entries:
        if entry.get("public") is True and entry.get("approved") is True:
            record = {key: entry[key] for key in ("id", "title", "version", "source")}
            if not all(isinstance(v, str) and v for v in record.values()):
                raise ValueError("invalid origin record")
            public.append(record)
    if len({x["id"] for x in public}) != len(public):
        raise ValueError("duplicate origin id")
    public.sort(key=lambda x: x["id"])
    return {"entries": public, "digest": digest(public)}


# QA: evidence gate. Empty, missing, or failed checks cannot pass.
def release_gate(required, results):
    required = set(required)
    return bool(required) and all(
        isinstance(results.get(k), dict) and results[k].get("passed") is True
        and isinstance(results[k].get("evidence"), str) and bool(results[k]["evidence"].strip())
        for k in required)
