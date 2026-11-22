"""Inspect OpenCode configuration without launching integrations or editing files."""

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit


MAX_BYTES = 1_048_576
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*[\s\S]*?\*/|\S')
LOCAL_BRIDGE_HOSTS = {"127.0.0.1", "localhost", "::1"}
RETIRED_NAMES = {"m4st-shell", "m4st-file", "shell_mcp", "file_mcp"}


def parse_jsonc(source):
    """Remove JSONC comments and trailing commas while preserving JSON strings."""
    tokens = [match for match in TOKEN.finditer(source) if not match[0].startswith(("//", "/*"))]
    edits = []
    last = 0
    for index, match in enumerate(tokens):
        edits.append(re.sub(r"\S", " ", source[last:match.start()]))
        trailing = (
            match[0] == "," and 0 < index < len(tokens) - 1
            and tokens[index - 1][0] not in {"{", "[", ",", ":"}
            and tokens[index + 1][0] in {"}", "]"}
        )
        edits.append(" " if trailing else match[0])
        last = match.end()
    edits.append(re.sub(r"\S", " ", source[last:]))
    return json.loads("".join(edits))


def finding(level, code, message):
    return {"level": level, "code": code, "message": message}


def old_mesh_url(value):
    if not isinstance(value, str):
        return False
    try:
        url = urlsplit(value)
        return (
            url.scheme in {"http", "https"} and url.hostname in LOCAL_BRIDGE_HOSTS
            and url.port == 8000 and url.path.rstrip("/") in {"/mcp", "/mcp/sse"}
        )
    except ValueError:
        return False


def entry_shape(group, entry):
    transport = entry.get("type")
    command = entry.get("command")
    url = entry.get("url")
    if group == "mcp":
        if "enabled" in entry and not isinstance(entry["enabled"], bool):
            return "Use a boolean value for enabled."
        if entry.get("enabled") is False and "type" not in entry:
            return None
        if transport == "local":
            if not isinstance(command, list) or not command or not all(isinstance(item, str) and item.strip() for item in command):
                return "OpenCode local MCP entries need a nonempty command array."
            return None
        if transport != "remote":
            return "OpenCode MCP entries need a local or remote type."
    elif transport not in (None, "stdio", "http", "sse", "remote"):
        return "Review the transport type for this MCP client."
    elif transport in (None, "stdio"):
        if not isinstance(command, str) or not command.strip():
            return "A stdio registration needs a command string."
        args = entry.get("args")
        if "args" in entry and (not isinstance(args, list) or not all(isinstance(item, str) for item in args)):
            return "Use an array of strings for args."
        return None
    return None if isinstance(url, str) and url.strip() else "A remote registration needs a URL."


def audit_config(data):
    if not isinstance(data, dict):
        return [finding("error", "object-required", "The configuration root must be a JSON object.")]

    issues = []
    if "providers" in data:
        issues.append(finding("warning", "legacy-provider-field", "OpenCode uses the top-level provider field (singular)."))
    for key in ("mcp", "mcpServers"):
        if key not in data:
            continue
        entries = data[key]
        if not isinstance(entries, dict):
            issues.append(finding("error", "invalid-mcp", f"{key} must be an object of server entries."))
            continue

        for name, entry in entries.items():
            if not isinstance(entry, dict):
                issues.append(finding("error", "invalid-entry", f"An entry in {key} must be an object."))
                continue
            shape = entry_shape(key, entry)
            if shape:
                issues.append(finding("error", "invalid-entry", shape))
            if entry.get("enabled") is False:
                continue

            command = entry.get("command")
            launch = list(command) if isinstance(command, list) else [command]
            args = entry.get("args")
            if isinstance(args, list):
                launch += args
            filenames = {
                argument.strip("\"'").replace("\\", "/").rsplit("/", 1)[-1].lower()
                for argument in launch if isinstance(argument, str)
            }
            if name.lower() in RETIRED_NAMES or filenames.intersection({"shell_mcp.py", "file_mcp.py"}):
                issues.append(finding("warning", "retired-launcher", "Remove or disable the retired MAST Shell or File MCP registration in your client."))
            if "pentest_mcp.py" in filenames:
                issues.append(finding("warning", "historical-integration", "Disable the historical MAST testing integration before using this workspace starter."))
            if name.lower() == "m4st-mesh" or old_mesh_url(entry.get("url")):
                issues.append(finding("warning", "retired-mesh", "Review the old M4ST Mesh registration. The reviewed M4STCLAW dashboard does not serve that MCP endpoint."))

    return issues


def inspect_file(path):
    try:
        if not path.is_file():
            return [finding("error", "missing-file", "Select an existing configuration file.")]
        with path.open("rb") as stream:
            payload = stream.read(MAX_BYTES + 1)
        if len(payload) > MAX_BYTES:
            return [finding("error", "file-too-large", "Configuration exceeds the 1 MiB diagnostic limit.")]
        data = parse_jsonc(payload.decode("utf-8-sig"))
    except UnicodeError:
        return [finding("error", "invalid-encoding", "Save the configuration as UTF-8.")]
    except json.JSONDecodeError as error:
        return [finding("error", "invalid-json", f"Check JSON or JSONC syntax near line {error.lineno}, column {error.colno}.")]
    except (OSError, RecursionError, ValueError):
        return [finding("error", "unreadable", "Could not read or parse the selected configuration.")]
    return audit_config(data)


def default_configs():
    specific = os.environ.get("OPENCODE_CONFIG")
    if specific:
        return [Path(specific).expanduser()]
    root = os.environ.get("OPENCODE_CONFIG_DIR") or os.environ.get("MAST_CONFIG") or os.environ.get("OPENWORK_CONFIG")
    directory = Path(root).expanduser() if root else Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "opencode"
    candidates = [directory / "opencode.jsonc", directory / "opencode.json"]
    return [path for path in candidates if path.is_file()] or candidates[:1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="Inspect one JSON or JSONC configuration file.")
    parser.add_argument("--json", action="store_true", help="Print findings as JSON.")
    args = parser.parse_args()
    reports = [{"file": str(path), "findings": inspect_file(path)} for path in ([args.config] if args.config else default_configs())]
    if args.json:
        print(json.dumps(reports, ensure_ascii=True))
    else:
        for report in reports:
            print(report["file"])
            for issue in report["findings"]:
                print(f"  {issue['level']}: {issue['message']}")
            if not report["findings"]:
                print("  No issues found by the offline checks.")
    return 1 if any(issue["level"] == "error" for report in reports for issue in report["findings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
