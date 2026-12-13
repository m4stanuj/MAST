"""MAST COMMAND CENTER: read-only, allowlisted summary of supplied task metadata."""
from collections import Counter
from knowledge import ident, checksum


def snapshot(records, allowed_ids):
    allowed = set(allowed_ids)
    safe, seen = [], set()
    for r in records:
        rid = ident(r["id"])
        if rid not in allowed:
            continue
        if rid in seen:
            raise ValueError("duplicate task")
        seen.add(rid)
        if r["state"] not in ("queued","running","blocked","done","failed"):
            raise ValueError("invalid state")
        # Deliberately omit arbitrary text, file contents, tokens and environment.
        safe.append({"id":rid,"state":r["state"]})
    safe.sort(key=lambda r:r["id"])
    return {"tasks":safe,"counts":dict(Counter(r["state"] for r in safe)),
            "digest":checksum(safe),"source":"supplied_metadata_not_live"}
