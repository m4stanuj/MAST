"""Deterministic advisory router. No API calls, shell execution or quota scraping."""
import argparse
import json

ROLES = {"medium": "mast-worker", "high": "mast-engineer",
         "xhigh": "mast-architect", "max": "mast-critical"}

def route(complexity=0, uncertainty=0, impact=0, failures=0,
          quota=None, independent=False, approval_required=False):
    for name, value in (("complexity", complexity), ("uncertainty", uncertainty),
                        ("impact", impact), ("failures", failures)):
        if type(value) is not int or not 0 <= value <= (10 if name == "failures" else 3):
            raise ValueError("invalid " + name)
    if quota is not None and (type(quota) is not int or not 0 <= quota <= 100):
        raise ValueError("quota must be an integer 0..100 or unknown")
    score = complexity + uncertainty + impact + min(failures, 3)
    effort = "max" if score >= 10 else "xhigh" if score >= 7 else "high" if score >= 3 else "medium"
    if failures >= 2 and effort == "medium":
        effort = "high"
    if impact == 3 and effort in ("medium", "high"):
        effort = "xhigh"
    state = "recommend"
    if approval_required:
        state = "approval_required"
    elif quota == 0 or (quota is not None and quota < 15 and effort != "medium"):
        state = "defer"
    concurrency = 2 if state == "recommend" and independent and quota is not None and quota >= 70 else 1
    if state != "recommend":
        concurrency = 0
    return {"effort": effort, "agent": ROLES[effort], "score": score,
            "state": state, "max_subagents": concurrency, "quota": quota,
            "quota_source": "manual" if quota is not None else "unknown"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("complexity", "uncertainty", "impact", "failures"):
        parser.add_argument("--" + name, type=int, default=0)
    parser.add_argument("--quota", type=int)
    parser.add_argument("--independent", action="store_true")
    parser.add_argument("--approval-required", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(route(**vars(args)), indent=2))
    except ValueError as error:
        parser.error(str(error))

if __name__ == "__main__":
    main()
