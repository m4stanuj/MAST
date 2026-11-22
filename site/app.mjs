import { inspectConfig, MAX_CONFIG_BYTES } from "./audit.mjs";

const get = id => document.getElementById(id);
const form = get("review-form");
const editor = get("config");
const file = get("file");
const fileName = get("file-name");
const editorStatus = get("editor-status");
const reportTag = get("report-tag");
const reportBody = get("report-body");
const clear = get("clear");
const fileHint = fileName.textContent;
const sample = `{
  // Example only. The retired bridge is disabled.
  "mcp": {
    "m4st-mesh": {
      "type": "remote",
      "url": "http://localhost:8000/mcp/sse",
      "enabled": false,
    },
    "documentation": {
      "type": "remote"
    },
  },
}`;
let fileOperation = 0;
let reviewedText = null;

function element(tag, text = "", className = "") {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
}

function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.classList.add("icon");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
    use.setAttribute("href", "#icon-" + name);
    svg.append(use);
    return svg;
}

function setTag(label, tone = "") {
    reportTag.textContent = label;
    reportTag.dataset.tone = tone;
}

function showState({ tag, tone, title, detail, symbol }) {
    const section = element("div", "", "center-state");
    const badge = element("span", "", "state-icon");
    badge.append(icon(symbol));
    section.append(badge, element("h3", title), element("p", detail));
    reportBody.replaceChildren(section);
    setTag(tag, tone);
}

function setEditorStatus(message = "", tone = "") {
    editorStatus.textContent = message;
    editorStatus.dataset.tone = tone;
}

function resetReport(edited = false) {
    showState({
        tag: edited ? "Unreviewed changes" : "Awaiting input",
        title: edited ? "Changes ready to review" : "Ready to inspect",
        detail: edited ? "Review your updated configuration to refresh the findings." :
            "Choose a config file, paste JSONC, or try the sample to see how the review works.",
        symbol: "scan"
    });
}

function formatDetails(report) {
    const groups = report.groups.map(group => group === "mcp" ? "OpenCode" : "MCP client");
    const count = report.entryCount;
    return `${count} registration${count === 1 ? "" : "s"}${groups.length ? " · " + groups.join(" and ") : ""}`;
}

function renderReport(report) {
    const total = report.findings.length;
    if (!total) {
        const count = report.entryCount;
        showState({
            tag: count ? "No findings" : "No registrations",
            tone: count ? "good" : "",
            title: count ? "No matching issues found" : "No MCP registrations found",
            detail: count ? formatDetails(report) : "Choose a file with an mcp or mcpServers section to inspect its registrations.",
            symbol: count ? "check" : "info"
        });
        return;
    }

    const priority = { error: 0, warning: 1, note: 2 };
    const ordered = [...report.findings].sort((a, b) => priority[a.severity] - priority[b.severity]);
    const tone = ordered[0].severity === "note" ? "" : ordered[0].severity;
    const summary = element("p", formatDetails(report), "summary");
    const list = element("ul", "", "findings");
    for (const finding of ordered.slice(0, 60)) {
        const row = element("li", "", "finding");
        row.dataset.severity = finding.severity;
        const badge = element("span", "", "finding-badge");
        badge.append(icon(finding.severity === "note" ? "info" : "alert"));
        const content = element("div");
        content.append(element("h3", finding.title), element("p", finding.scope, "scope"), element("p", finding.detail));
        row.append(badge, content);
        list.append(row);
    }
    reportBody.replaceChildren(summary, list);
    if (total > 60) reportBody.append(element("p", "Showing the first 60 findings.", "summary"));
    setTag(total + (total === 1 ? " finding" : " findings"), tone);
}

function review() {
    const text = editor.value;
    reviewedText = text;
    editor.removeAttribute("aria-invalid");
    if (!text.trim()) {
        resetReport();
        setEditorStatus("Choose a JSON or JSONC file, or paste your configuration.", "error");
        editor.focus();
        return;
    }
    if (text.length > MAX_CONFIG_BYTES || new TextEncoder().encode(text).length > MAX_CONFIG_BYTES) {
        editor.setAttribute("aria-invalid", "true");
        showState({
            tag: "Size limit", tone: "error", title: "Configuration exceeds 1 MiB",
            detail: "Provide a smaller configuration file or paste just the MCP registration object.", symbol: "alert"
        });
        return;
    }
    setEditorStatus();
    try {
        renderReport(inspectConfig(text));
    } catch (error) {
        if (!(error instanceof SyntaxError)) throw error;
        editor.setAttribute("aria-invalid", "true");
        const position = error.message.match(/position\s+(\d+)/i);
        const line = position ? text.slice(0, Number(position[1])).split(/\r?\n/).length : null;
        const hint = error.message === "Close the block comment with */." ? error.message :
            line ? `Check quotes, commas, and brackets near line ${line}, then review again.` :
                "Check quotes, commas, and brackets, then review again.";
        showState({ tag: "Invalid JSONC", tone: "error", title: "Configuration could not be parsed", detail: hint, symbol: "alert" });
    }
}

form.addEventListener("submit", event => {
    event.preventDefault();
    review();
});
editor.addEventListener("input", () => {
    fileOperation++;
    editor.removeAttribute("aria-invalid");
    file.value = "";
    fileName.textContent = fileHint;
    setEditorStatus();
    clear.disabled = !editor.value;
    if (reviewedText !== editor.value) resetReport(Boolean(editor.value.trim()));
});
get("sample").addEventListener("click", () => {
    fileOperation++;
    editor.value = sample;
    file.value = "";
    fileName.textContent = "Built-in sample";
    clear.disabled = false;
    review();
});
clear.addEventListener("click", () => {
    fileOperation++;
    editor.value = "";
    file.value = "";
    fileName.textContent = fileHint;
    reviewedText = null;
    clear.disabled = true;
    editor.removeAttribute("aria-invalid");
    setEditorStatus();
    resetReport();
    editor.focus();
});
file.addEventListener("change", async () => {
    const operation = ++fileOperation;
    const selected = file.files[0];
    if (!selected) return;
    if (selected.size > MAX_CONFIG_BYTES) {
        file.value = "";
        setEditorStatus("Choose a configuration file under 1 MiB.", "error");
        return;
    }
    try {
        const content = await selected.text();
        if (operation !== fileOperation) return;
        editor.value = content;
        fileName.textContent = selected.name;
        clear.disabled = false;
        review();
    } catch {
        if (operation !== fileOperation) return;
        file.value = "";
        setEditorStatus("The file could not be read. Choose it again or paste its contents.", "error");
    }
});
