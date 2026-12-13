"""OMEGA GENESIS, CANON, EMBODIMENT and DIRECTOR: headless synthetic simulations."""
from copy import deepcopy
from itertools import combinations
import math
import random
from knowledge import ident, checksum


def simulate(seed, residents, ticks):
    """Seeded two-activity routine simulation; no LLM, physics or real persons."""
    if type(seed) is not int or type(ticks) is not int or not 0 <= ticks <= 10000:
        raise ValueError("invalid seed or tick count")
    names = sorted(ident(r) for r in residents)
    if not names or len(names) > 100 or len(set(names)) != len(names):
        raise ValueError("invalid population")
    rng = random.Random(seed)
    ties = {a+"|"+b:0 for a,b in combinations(names,2)}
    routines = {n:{"work":0,"leisure":0} for n in names}
    for tick in range(ticks):
        locations = {}
        for n in names:
            activity = "work" if rng.randrange(4) < 3 else "leisure"
            routines[n][activity] += 1
            locations[n] = activity
        for a,b in combinations(names,2):
            key = a+"|"+b
            if locations[a] == locations[b]:
                ties[key] = min(100,ties[key]+1)
    result = {"seed":seed,"ticks":ticks,"routines":routines,"relationships":ties}
    return {"state":result,"digest":checksum(result)}


def visible_facts(facts, known, tick):
    """Return only discovered facts whose unlock tick has arrived."""
    if type(tick) is not int or tick < 0:
        raise ValueError("invalid tick")
    known = set(known)
    out = {}
    for fact, record in sorted(facts.items()):
        ident(fact)
        unlock = record["unlock"]
        if type(unlock) is not int or unlock < 0:
            raise ValueError("invalid unlock tick")
        if fact in known and tick >= unlock:
            out[fact] = deepcopy(record["value"])
    return out


def timeline_ok(milestones, completed):
    """Canonical milestones must be a prefix in order, with no skips."""
    milestones, completed = list(milestones), list(completed)
    if len(set(milestones)) != len(milestones):
        raise ValueError("duplicate milestone")
    return completed == milestones[:len(completed)]


def interact(actor, obj, action, distance):
    """Pure decision-to-animation intent; actual engine must enforce physics and ownership."""
    if not math.isfinite(distance) or distance < 0:
        raise ValueError("invalid distance")
    if action not in {"sit","inspect","operate"}:
        return {"accepted":False,"reason":"unknown_action"}
    if action not in obj.get("affordances",()) or actor.get("role") not in obj.get("roles",()):
        return {"accepted":False,"reason":"not_permitted"}
    if distance > 1.5 or obj.get("occupied") is not False:
        return {"accepted":False,"reason":"unreachable_or_busy"}
    return {"accepted":True,"animation":action,"object":ident(obj["id"])}


def choose_cue(cues, known, tick, tension, last_played):
    """Choose a presentation-only cue with knowledge and cooldown gates."""
    if type(tick) is not int or tick < 0 or not math.isfinite(tension) or not 0 <= tension <= 1:
        raise ValueError("invalid pacing inputs")
    eligible = []
    known = set(known)
    for c in cues:
        cid = ident(c["id"])
        if type(c["cooldown"]) is not int or c["cooldown"] < 0 or not math.isfinite(c["target"]) or not 0 <= c["target"] <= 1:
            raise ValueError("invalid cue")
        if not c.get("presentation_only",False) or not set(c.get("requires",())) <= known:
            continue
        if cid in last_played and tick-last_played[cid] < c["cooldown"]:
            continue
        eligible.append(c)
    if not eligible:
        return None
    return min(eligible,key=lambda c:(abs(c["target"]-tension),c["id"]))["id"]
