"""Advisory capability selection, not a launcher or quota reader."""
from dataclasses import dataclass
from fractions import Fraction
from arena import valid_id


@dataclass(frozen=True)
class Agent:
    id: str
    capabilities: frozenset
    authorized: bool
    online: bool
    quota: int | None = None
    successes: int = 0
    attempts: int = 0

    def __post_init__(self):
        if not valid_id(self.id) or not all(valid_id(x) for x in self.capabilities):
            raise ValueError("invalid agent or capability")
        if type(self.authorized) is not bool or type(self.online) is not bool:
            raise ValueError("explicit state required")
        if self.quota is not None and (type(self.quota) is not int or not 0 <= self.quota <= 100):
            raise ValueError("invalid quota")
        if type(self.successes) is not int or type(self.attempts) is not int or not 0 <= self.successes <= self.attempts:
            raise ValueError("invalid history")


def select(agents, required, *, quota_floor=1):
    """Caller supplies comparable task-family history and explicit host state.
    Unknown quota is flagged, not treated as known available capacity.
    Laplace-smoothed success rate avoids preferring one lucky result absolutely.
    """
    required = frozenset(required)
    if not required or not all(valid_id(x) for x in required):
        raise ValueError("required capabilities must be explicit")
    if type(quota_floor) is not int or not 1 <= quota_floor <= 100:
        raise ValueError("invalid quota floor")
    seen, eligible, excluded = set(), [], {}
    for a in agents:
        if a.id in seen:
            raise ValueError("duplicate agent")
        seen.add(a.id)
        reason = ("unauthorized" if not a.authorized else
                  "offline" if not a.online else
                  "missing_capabilities" if not required <= a.capabilities else
                  "quota_unknown" if a.quota is None else
                  "quota_low" if a.quota < quota_floor else None)
        if reason:
            excluded[a.id] = reason
        else:
            eligible.append(a)
    eligible.sort(key=lambda a: (-Fraction(a.successes+1, a.attempts+2), -a.attempts, a.id))
    return {"selected": eligible[0].id if eligible else None,
            "candidates": [a.id for a in eligible], "excluded": excluded,
            "state": "recommend" if eligible else "blocked"}
