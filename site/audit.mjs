export const MAX_CONFIG_BYTES = 1024 * 1024;

const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const isString = value => typeof value === "string" && value.trim() !== "";
const isCommandArray = value => Array.isArray(value) && value.length > 0 && value.every(isString);

function stripComments(text) {
    // Keep offsets stable for parser diagnostics, including line breaks.
    let result = "";
    let quoted = false;
    for (let index = 0; index < text.length; index++) {
        const character = text[index];
        const next = text[index + 1];
        if (quoted) {
            result += character;
            if (character === "\\" && next !== undefined) {
                result += next;
                index++;
            } else if (character === '"') {
                quoted = false;
            }
        } else if (character === '"') {
            quoted = true;
            result += character;
        } else if (character === "/" && next === "/") {
            let end = index + 2;
            while (end < text.length && text[end] !== "\n" && text[end] !== "\r") end++;
            result += " ".repeat(end - index);
            index = end - 1;
        } else if (character === "/" && next === "*") {
            const end = text.indexOf("*/", index + 2);
            if (end < 0) throw new SyntaxError("Close the block comment with */.");
            result += text.slice(index, end + 2).replace(/[^\r\n]/g, " ");
            index = end + 1;
        } else {
            result += character;
        }
    }
    return result;
}

function stripTrailingCommas(text) {
    let result = "";
    let quoted = false;
    let previous = "";
    for (let index = 0; index < text.length; index++) {
        const character = text[index];
        if (quoted) {
            result += character;
            if (character === "\\" && index + 1 < text.length) {
                result += text[++index];
            } else if (character === '"') {
                quoted = false;
                previous = character;
            }
        } else if (character === '"') {
            quoted = true;
            result += character;
        } else if (character === "," && previous && !"{[,:".includes(previous)) {
            let next = index + 1;
            while (next < text.length && /[ \t\r\n]/.test(text[next])) next++;
            result += text[next] === "}" || text[next] === "]" ? " " : character;
            previous = ",";
        } else {
            result += character;
            if (!/[ \t\r\n]/.test(character)) previous = character;
        }
    }
    return result;
}

export function parseJsonc(text) {
    return JSON.parse(stripTrailingCommas(stripComments(text.replace(/^\uFEFF/, " "))));
}

const retiredNames = new Set(["m4st-shell", "m4st-file", "shell_mcp", "file_mcp"]);
const retiredPath = /(?:^|[\\/])(?:shell|file)_mcp\.py$/i;

function retiredEntry(name, entry) {
    const command = Array.isArray(entry.command) ? entry.command : [entry.command];
    const args = Array.isArray(entry.args) ? entry.args : [];
    return retiredNames.has(name.toLowerCase()) ||
        [...command, ...args].some(part => typeof part === "string" &&
            retiredPath.test(part.trim().replace(/^['"]|['"]$/g, "")));
}

function obsoleteBridge(name, value) {
    if (name.toLowerCase() === "m4st-mesh") return true;
    if (typeof value !== "string") return false;
    try {
        const url = new URL(value);
        return ["http:", "https:"].includes(url.protocol) &&
            ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname) &&
            url.port === "8000" && /^\/mcp(?:\/sse)?\/?$/.test(url.pathname);
    } catch {
        return false;
    }
}

function validRemoteUrl(value) {
    if (!isString(value)) return false;
    if (/\{(?:env|file):[^}]+\}|\$\{[^}]+\}/.test(value)) return true;
    try {
        return ["http:", "https:"].includes(new URL(value).protocol);
    } catch {
        return false;
    }
}

function entryShape(group, entry) {
    if (!isObject(entry)) return "Set this registration to an object.";
    if (group === "mcp" && Object.hasOwn(entry, "enabled") && typeof entry.enabled !== "boolean") {
        return "Use a boolean for enabled.";
    }
    if (group === "mcp") {
        if (entry.enabled === false && !Object.hasOwn(entry, "type")) return null;
        if (entry.type === "local") {
            return isCommandArray(entry.command) ? null : "Use a nonempty command array for an OpenCode local registration.";
        }
        if (entry.type === "remote") {
            return validRemoteUrl(entry.url) ? null : "Provide an HTTP or HTTPS URL for the remote registration.";
        }
        return "Set the OpenCode registration type to local or remote.";
    }
    if (entry.type === "http" || entry.type === "sse" || entry.type === "remote") {
        return validRemoteUrl(entry.url) ? null : "Provide an HTTP or HTTPS URL for the remote registration.";
    }
    if (entry.type !== undefined && entry.type !== "stdio") {
        return "Review the transport type for this MCP client.";
    }
    if (!isString(entry.command)) return "Provide a command string for this stdio registration.";
    return entry.args === undefined || (Array.isArray(entry.args) && entry.args.every(arg => typeof arg === "string"))
        ? null : "Set args to an array of strings.";
}

export function inspectConfig(text) {
    const config = parseJsonc(text);
    const report = { groups: [], entryCount: 0, findings: [] };
    const add = (severity, rule, scope, title, detail) =>
        report.findings.push({ severity, rule, scope, title, detail });

    if (!isObject(config)) {
        add("error", "root-shape", "Configuration", "Expected a configuration object", "Use a JSON object as the top-level value.");
        return report;
    }

    for (const group of ["mcp", "mcpServers"]) {
        if (!Object.hasOwn(config, group)) continue;
        const registrations = config[group];
        if (!isObject(registrations)) {
            add("error", "group-shape", group, "Expected a registration object", "Use an object keyed by registration name.");
            continue;
        }

        report.groups.push(group);
        for (const [name, entry] of Object.entries(registrations)) {
            report.entryCount++;
            const scope = `${group} / ${name}`;
            const shape = entryShape(group, entry);
            if (shape) add("error", "entry-shape", scope, "Review configuration shape", shape);
            if (!isObject(entry)) continue;

            const disabled = entry.enabled === false;
            if (retiredEntry(name, entry)) {
                add(disabled ? "note" : "warning", "retired-local", scope,
                    disabled ? "Retired registration is disabled" : "Retired MAST registration",
                    "Remove the old Shell or File MCP entry. Use your editor’s workspace-scoped tools for file and terminal work.");
            }
            if (obsoleteBridge(name, entry.url)) {
                add(disabled ? "note" : "warning", "obsolete-bridge", scope,
                    disabled ? "Obsolete bridge is disabled" : "Obsolete M4ST Mesh bridge",
                    "Remove the old bridge entry. The reviewed M4STCLAW dashboard no longer exposes it.");
            }
        }
    }

    return report;
}
