"""MAST REPLAY and ATLAS: deterministic, synthetic-data research primitives."""
from copy import deepcopy
import hashlib
import json
import re


def checksum(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ident(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value):
        raise ValueError("invalid identifier")
    return value


def replay(initial, events):
    """Replay a toy resource ledger; invalid operations stop at the last good state."""
    state = deepcopy(initial)
    if not isinstance(state, dict) or any(type(v) is not int or v < 0 for v in state.values()):
        raise ValueError("invalid initial ledger")
    for key in state:
        ident(key)
    history = []
    for i, event in enumerate(events, 1):
        if not isinstance(event, dict) or set(event) != {"op", "resource", "amount"}:
            return {"state":state,"history":history,"failure":i,"reason":"invalid_event","digest":checksum(state)}
        key, amount, op = event["resource"], event["amount"], event["op"]
        if not isinstance(key, str) or key not in state or type(amount) is not int or amount <= 0 or op not in ("add","consume"):
            return {"state":state,"history":history,"failure":i,"reason":"invalid_event","digest":checksum(state)}
        if op == "consume" and state[key] < amount:
            return {"state":state,"history":history,"failure":i,"reason":"insufficient_resource","digest":checksum(state)}
        state[key] += amount if op == "add" else -amount
        history.append(checksum(state))
    return {"state":state,"history":history,"failure":None,"reason":None,"digest":checksum(state)}


def counterfactual(initial, baseline, alternatives):
    """Compare independent pure-state replays, never execute captured commands."""
    original = replay(initial, baseline)
    candidates = {ident(name):replay(initial, events) for name, events in sorted(alternatives.items())}
    return {"baseline":original,"alternatives":candidates}


class Atlas:
    """Immutable versioned nodes with provenance and acyclic dependencies."""
    def __init__(self):
        self._nodes = {}

    def add(self, node, version, source, dependencies=()):
        key = ident(node)+"@"+ident(version)
        if key in self._nodes:
            raise ValueError("version already registered")
        if not isinstance(source,str) or not source.strip():
            raise ValueError("source required")
        deps = tuple(sorted(set(dependencies)))
        if any(d not in self._nodes for d in deps):
            raise ValueError("dependencies must exist first")
        self._nodes[key] = {"source":source,"dependencies":deps}
        return key

    def closure(self, key):
        if key not in self._nodes:
            raise ValueError("unknown node")
        visited, order = set(), []
        def visit(current):
            if current in visited:
                return
            visited.add(current)
            for dep in self._nodes[current]["dependencies"]:
                visit(dep)
            order.append(current)
        visit(key)
        return order

    def export(self):
        return deepcopy(self._nodes)
