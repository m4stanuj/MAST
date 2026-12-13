"""Fail-closed logical action policy. Not an OS sandbox or approval service."""
from dataclasses import dataclass
import re


def clean_relative(path):
    if not isinstance(path, str) or not path or len(path) > 240:
        return False
    for part in path.split("/"):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", part) or part in (".", "..") or part.endswith("."):
            return False
        stem = part.split(".")[0].upper()
        if stem in {"CON","PRN","AUX","NUL"} or re.fullmatch(r"(COM|LPT)[1-9]", stem):
            return False
    return True


def sensitive(path):
    for part in path.lower().split("/"):
        if (part in {".git",".ssh",".aws",".gnupg","credentials","secrets","id_rsa","id_ed25519"}
                or part.startswith(".env") or part.endswith((".pem",".key",".pfx",".p12"))):
            return True
    return False


@dataclass(frozen=True)
class Policy:
    roots: tuple
    permissions: frozenset

    def __post_init__(self):
        if not self.roots or not all(clean_relative(p) and not sensitive(p) for p in self.roots):
            raise ValueError("invalid scope")
        if not self.permissions <= {"read","write","test"}:
            raise ValueError("unknown permission")


def decide(policy, action, path):
    """Check a logical request only. A trusted executor must resolve symlinks,
    junctions, filesystem case aliases, process permissions and TOCTOU races.
    A test request is not permission to execute arbitrary commands.
    """
    if action not in {"read","write","test","delete","publish","purchase","credential","permission"}:
        return {"decision":"deny","reason":"unknown_action"}
    if action in {"credential","permission"}:
        return {"decision":"deny","reason":"sensitive_action"}
    if not clean_relative(path) or sensitive(path):
        return {"decision":"deny","reason":"unsafe_path"}
    if not any(path == root or path.startswith(root+"/") for root in policy.roots):
        return {"decision":"deny","reason":"out_of_scope"}
    if action in {"delete","publish","purchase"}:
        return {"decision":"approval_required","reason":"external_or_irreversible"}
    if action not in policy.permissions:
        return {"decision":"deny","reason":"missing_permission"}
    return {"decision":"allow","reason":"within_logical_scope"}
