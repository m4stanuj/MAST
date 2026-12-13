"""MAST FORGE, PROVENANCE and OMEGA EDGE: conservative advisory checks."""
import hashlib
import math
from knowledge import ident, checksum


def asset_report(manifest, limits):
    """Check caller-supplied asset metadata, not actual glTF geometry."""
    ident(manifest["id"])
    failures = []
    for metric in ("triangles","texture_bytes","bones"):
        actual, maximum = manifest[metric], limits[metric]
        if type(actual) is not int or type(maximum) is not int or actual < 0 or maximum < 0:
            raise ValueError("invalid asset metric")
        if actual > maximum:
            failures.append(metric)
    if manifest.get("animated") is True and (manifest["bones"] == 0 or manifest.get("rig_validated") is not True):
        failures.append("rig")
    if manifest.get("format") not in ("gltf","glb"):
        failures.append("format")
    if manifest.get("validator_passed") is not True:
        failures.append("external_validator")
    return {"id":manifest["id"],"passed":not failures,"failures":failures,"measured_by":"caller"}


def provenance_record(asset_id, data, expected_sha256, source, license_id, approved, allowed_licenses):
    """Compare actual bytes; license approval is a caller decision, not legal verification."""
    ident(asset_id)
    if not isinstance(data,bytes) or not isinstance(source,str) or not source.strip():
        raise ValueError("bytes and source required")
    observed = hashlib.sha256(data).hexdigest()
    allowed = isinstance(license_id,str) and license_id in set(allowed_licenses)
    return {"id":asset_id,"sha256":observed,"source":source,"license":license_id,
            "hash_match":observed == expected_sha256,
            "approved":approved is True and allowed and observed == expected_sha256}


def budget_plan(jobs, *, cpu_ms, vram_mb, inference_available):
    """Admission control using supplied estimates; offline fallback never calls a model."""
    if type(inference_available) is not bool or not all(math.isfinite(x) and x >= 0 for x in (cpu_ms,vram_mb)):
        raise ValueError("invalid resource budget")
    used_cpu = used_vram = 0
    decisions, seen = [], set()
    for job in sorted(jobs,key=lambda j:(-j["priority"],j["id"])):
        jid = ident(job["id"])
        if jid in seen:
            raise ValueError("duplicate job")
        seen.add(jid)
        c,v = job["cpu_ms"],job["vram_mb"]
        if not all(math.isfinite(x) and x >= 0 for x in (c,v)):
            raise ValueError("invalid estimated resource use")
        if not inference_available or used_cpu+c > cpu_ms or used_vram+v > vram_mb:
            decisions.append({"id":jid,"mode":"authored_fallback"})
        else:
            used_cpu += c
            used_vram += v
            decisions.append({"id":jid,"mode":"inference_candidate"})
    return {"decisions":decisions,"reserved_cpu_ms":used_cpu,"reserved_vram_mb":used_vram,
            "basis":"caller_estimates"}
