"""Pure planning and validation primitives; no engine or network execution."""
from dataclasses import dataclass
import hashlib
import re
import math


def nonnegative(n):
    if type(n) is not int or n < 0:
        raise ValueError("nonnegative integer required")
    return n


def forge(vertices, triangles, texture_bytes, limits):
    """Validate supplied mesh metadata, not the mesh itself."""
    values = dict(vertices=vertices, triangles=triangles, texture_bytes=texture_bytes)
    if set(limits) != set(values):
        raise ValueError("explicit limits required")
    violations = [k for k,v in values.items() if nonnegative(v)>nonnegative(limits[k])]
    return {"accepted":not violations,"violations":violations}


def embodiment(activity, distance, permitted, available):
    """Select a symbolic animation cue, not physical movement."""
    if not math.isfinite(distance) or distance < 0:
        raise ValueError("invalid distance")
    if activity not in {"walk","sit","work","talk","idle"}:
        return "idle"
    if activity not in permitted or activity not in available:
        return "idle"
    if activity in {"sit","work","talk"} and distance > 2:
        return "walk" if "walk" in permitted and "walk" in available else "idle"
    return activity


@dataclass(frozen=True)
class Cue:
    id: str
    priority: int
    min_stage: int
    cooldown: int


def director(cues, stage, now, last_played, blocked=False):
    """Select an eligible cue; caller owns playback and timestamps."""
    nonnegative(stage)
    nonnegative(now)
    if blocked:
        return None
    eligible=[]
    seen=set()
    for c in cues:
        if c.id in seen:
            raise ValueError("duplicate cue")
        seen.add(c.id)
        nonnegative(c.priority)
        nonnegative(c.min_stage)
        nonnegative(c.cooldown)
        last=last_played.get(c.id)
        if last is not None and nonnegative(last)>now:
            raise ValueError("future playback")
        if stage>=c.min_stage and (last is None or now-last>=c.cooldown):
            eligible.append(c)
    return min(eligible,key=lambda c:(-c.priority,c.id)).id if eligible else None


def edge(jobs, budget):
    """Allocate integer work units, not measured GPU memory or latency."""
    remaining=nonnegative(budget)
    jobs=tuple(jobs)
    selected=[]
    seen=set()
    for job in jobs:
        if job[0] in seen:
            raise ValueError("duplicate job")
        seen.add(job[0])
        nonnegative(job[1])
        nonnegative(job[2])
    for name,priority,cost in sorted(jobs,key=lambda j:(-j[1],j[0])):
        if cost<=remaining:
            selected.append(name)
            remaining-=cost
    return {"selected":selected,"remaining":remaining}


def provenance(data, expected_sha, license_id, reviewed):
    """Check bytes against expected hash and explicit review flag, not legal rights."""
    if not isinstance(data,bytes) or not isinstance(expected_sha,str) or not re.fullmatch(r"[0-9a-f]{64}",expected_sha):
        raise ValueError("bytes and SHA256 required")
    if type(reviewed) is not bool:
        raise ValueError("explicit review required")
    match=hashlib.sha256(data).hexdigest()==expected_sha
    return {"integrity":match,"review_recorded":reviewed,
            "eligible":match and reviewed and isinstance(license_id,str) and bool(license_id.strip())}


def command_center(records):
    """Aggregate explicit statuses, never infer completion from missing data."""
    states={"planned","prototype","testing","verified","blocked"}
    counts={s:0 for s in sorted(states)}
    seen=set()
    for name,state in records:
        if name in seen or state not in states:
            raise ValueError("duplicate module or unknown state")
        seen.add(name)
        counts[state]+=1
    return {"total":len(seen),"counts":counts}
