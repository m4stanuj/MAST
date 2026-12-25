"""Generate opt-in, project-scoped agent templates; never launch a host."""
import argparse
import json
from pathlib import Path

from router import ROLES

HOSTS = {"codex": ".codex/agents", "claude": ".claude/agents",
         "antigravity": ".agents/agents", "gemini": ".gemini/agents",
         "opencode": ".opencode/agents", "cursor": ".cursor/agents"}
TASKS = {
    "medium": "Implement routine bounded changes and tests.",
    "high": "Resolve complex integration and debugging tasks; reproduce failures.",
    "xhigh": "Review cross-system architecture and alternatives; do not edit files.",
    "max": "Investigate critical failures and security risks; do not edit files.",
}


def render(host, bindings=None):
    if host not in HOSTS:
        raise ValueError("unknown host")
    if bindings is None:
        bindings = {}
    if not isinstance(bindings, dict) or set(bindings) - set(ROLES):
        raise ValueError("bindings must map known effort tiers to objects")
    files = {}
    for tier, name in ROLES.items():
        binding = bindings.get(tier, {})
        allowed = {"model", "effort"} if host in ("codex", "claude") else {"model"}
        if not isinstance(binding, dict) or set(binding) - allowed:
            raise ValueError("unsupported binding for " + host)
        if any(not isinstance(v, str) or not v.strip() or any(ord(c) < 32 for c in v)
               for v in binding.values()):
            raise ValueError("bindings must be nonempty single-line strings")
        if "effort" in binding and binding["effort"] not in ("low", "medium", "high", "xhigh", "max"):
            raise ValueError("unsupported effort")
        if host == "antigravity" and binding.get("model", "inherit") not in ("inherit", "flash", "pro"):
            raise ValueError("Antigravity uses inherit, flash or pro tiers")
        body = TASKS[tier] + " Stay within inherited permissions. Report evidence, tests, and blockers. Do not delegate recursively."
        fields = {"name": name, "description": TASKS[tier]}
        if host == "codex":
            if "model" in binding:
                fields["model"] = binding["model"]
            if "effort" in binding:
                fields["model_reasoning_effort"] = binding["effort"]
            fields["developer_instructions"] = body
            content = "".join(k + " = " + json.dumps(v, ensure_ascii=False) + "\n" for k, v in fields.items())
            suffix = ".toml"
        else:
            if host == "opencode":
                fields["mode"] = "subagent"
            if host == "antigravity":
                fields["mainAgent"] = False
                fields["subagent"] = True
            if host == "gemini":
                fields["kind"] = "local"
            if "model" in binding:
                fields["model"] = binding["model"]
            if "effort" in binding:
                fields["effort"] = binding["effort"]
            content = "---\n" + "".join(k + ": " + json.dumps(v, ensure_ascii=False) + "\n" for k, v in fields.items()) + "---\n\n" + body + "\n"
            suffix = ".md"
        files[HOSTS[host] + "/" + name + suffix] = content
    return files


def export(host, output, bindings=None):
    files = render(host, bindings)
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    for relative, content in files.items():
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=HOSTS)
    parser.add_argument("--bindings", type=Path, help="reviewed JSON mapping of tiers to host model/effort")
    parser.add_argument("--out", type=Path, help="new staging directory; omit for preview")
    args = parser.parse_args()
    try:
        bindings = json.loads(args.bindings.read_text(encoding="utf-8")) if args.bindings else None
        files = export(args.host, args.out, bindings) if args.out else render(args.host, bindings)
        print(json.dumps(files, indent=2, ensure_ascii=False))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
