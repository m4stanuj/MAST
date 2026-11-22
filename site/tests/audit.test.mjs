import assert from "node:assert/strict";
import test from "node:test";
import { inspectConfig, parseJsonc } from "../audit.mjs";

test("preserves URLs and JSON escapes with comments and trailing commas", () => {
    const input = "\uFEFF{\r\n// note\r\n" + '"url":"https://example.invalid/mcp", /* multiline\nnote */ "nested":["a\\"//b","c/*d*/",],}';
    assert.deepEqual(parseJsonc(input), { url: "https://example.invalid/mcp", nested: ['a"//b', "c/*d*/"] });
});

test("rejects malformed JSON and misplaced separators", () => {
    for (const text of ["{,}", "[,]", '{"a":,}', '{"a":1,,}', '{"a": /* broken', '{"a": "unclosed}']) {
        assert.throws(() => parseJsonc(text), SyntaxError, text);
    }
});

test("accepts valid OpenCode and MCP-client shapes", () => {
    const config = {
        mcp: {
            a: { type: "local", command: ["local-tool", "--version"] },
            b: { type: "remote", url: "{env:LOCAL_TOOL_URL}" },
            c: { enabled: false }
        },
        mcpServers: {
            d: { command: "local-tool", args: ["--version"] },
            e: { type: "http", url: "https://example.invalid/mcp" }
        }
    };
    assert.deepEqual(inspectConfig(JSON.stringify(config)), { groups: ["mcp", "mcpServers"], entryCount: 5, findings: [] });
});

test("distinguishes invalid root, groups, and entries", () => {
    assert.equal(inspectConfig("[]").findings[0].rule, "root-shape");
    const report = inspectConfig('{"mcp": [], "mcpServers": {"bad": null, "endpoint": {"type":"sse","url":"file:///tmp/a"}}}');
    assert.equal(report.entryCount, 2);
    assert.deepEqual(report.findings.map(entry => entry.rule), ["group-shape", "entry-shape", "entry-shape"]);
});

test("recognizes names and paths without echoing environment, commands, or URLs", () => {
    const value = JSON.stringify({
        mcp: {
            "redirected-script": { type: "local", command: ["python", "C:\\path\\file_mcp.py"], environment: { TEST: "DEMO_SECRET" } },
            "retired-bridge": { type: "remote", url: "http://127.0.0.1:8000/mcp/sse?token=DEMO_SECRET", enabled: false },
            "other-application": { type: "remote", url: "https://example.invalid:8000/mcp/sse" }
        },
        mcpServers: {
            "m4st-shell": { command: "local-tool" },
            "m4st-mesh": { type: "remote", url: "http://localhost:9000/bridge" }
        }
    });
    const report = inspectConfig(value);
    assert.deepEqual(report.findings.map(({ severity, rule }) => [severity, rule]), [
        ["warning", "retired-local"], ["note", "obsolete-bridge"], ["warning", "retired-local"], ["warning", "obsolete-bridge"]
    ]);
    assert.doesNotMatch(JSON.stringify(report), /DEMO_SECRET|file_mcp\.py|localhost|local-tool/);
});
