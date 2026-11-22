"""MAST desktop configuration workspace."""

import argparse
from pathlib import Path
import tkinter as tk
from tkinter import filedialog

from mcp_servers.mcp_doctor import inspect_file


BG = "#101b17"
PANEL = "#182721"
INK = "#edf8f0"
MUTED = "#bad0c3"
GREEN = "#a5efbc"
AMBER = "#f1ce94"
RED = "#ffb9ab"


class Workspace:
    def __init__(self, root):
        self.root = root
        root.title("MAST Workspace")
        root.geometry("720x540")
        root.minsize(520, 435)
        root.configure(bg=BG)

        main = tk.Frame(root, bg=BG, padx=26, pady=26)
        main.pack(fill="both", expand=True)
        tk.Label(main, text="MAST  /  WORKSPACE", fg=GREEN, bg=BG, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(main, text="Configuration doctor", fg=INK, bg=BG, font=("Segoe UI", 25, "bold")).pack(anchor="w", pady=(8, 2))
        tk.Label(main, text="Review an OpenCode JSON or JSONC file on this PC.",
                 fg=MUTED, bg=BG, font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 18))
        self.open_button = tk.Button(main, text="Choose config…", command=self.choose, bg=GREEN, fg=BG,
                                     activebackground="#c1f9d1", activeforeground=BG, relief="flat",
                                     padx=16, pady=8, font=("Segoe UI", 10, "bold"))
        self.open_button.pack(anchor="w")
        self.status = tk.StringVar(value="No configuration selected")
        tk.Label(main, textvariable=self.status, fg=INK, bg=BG, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(18, 6))

        panel = tk.Frame(main, bg=PANEL)
        panel.pack(fill="both", expand=True)
        scrollbar = tk.Scrollbar(panel, orient="vertical")
        scrollbar.pack(fill="y", side="right")
        self.results = tk.Text(panel, bg=PANEL, fg=INK, font=("Segoe UI", 11), relief="flat",
                               borderwidth=0, padx=14, pady=12, wrap="word", yscrollcommand=scrollbar.set)
        self.results.pack(fill="both", expand=True)
        scrollbar.configure(command=self.results.yview)
        for label, color in (("error", RED), ("warning", AMBER), ("ready", GREEN)):
            self.results.tag_configure(label, foreground=color, font=("Segoe UI", 11, "bold"))
        self.render("Choose a configuration file to check its syntax and legacy registrations.")
        root.bind("<Control-o>", lambda event: self.choose())
        self.open_button.focus_set()

    def choose(self):
        selected = filedialog.askopenfilename(
            parent=self.root, title="Choose an OpenCode configuration",
            filetypes=[("JSON and JSONC", ("*.json", "*.jsonc")), ("All files", "*")],
        )
        if selected:
            self.show_file(Path(selected))

    def render(self, message, issues=()):
        self.results.configure(state="normal")
        self.results.delete("1.0", "end")
        if issues:
            for issue in issues:
                level = issue["level"]
                self.results.insert("end", level.title() + "\n", level)
                self.results.insert("end", issue["message"] + "\n\n")
        else:
            self.results.insert("end", message)
        self.results.configure(state="disabled")

    def show_file(self, path):
        issues = inspect_file(path)
        count = len(issues)
        suffix = "finding" if count == 1 else "findings"
        self.status.set(f"{path.name}  ·  {count} {suffix}")
        self.render("No issues found by the offline checks.", issues)
        return issues


def main():
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--check", type=Path, help="Check a file and return a status code without opening a window.")
    arguments.add_argument("--ui-smoke", type=Path, help=argparse.SUPPRESS)
    args = arguments.parse_args()
    if args.check:
        return int(any(issue["level"] == "error" for issue in inspect_file(args.check)))

    root = tk.Tk()
    if args.ui_smoke:
        root.withdraw()
    workspace = Workspace(root)
    if args.ui_smoke:
        try:
            findings = workspace.show_file(args.ui_smoke)
            root.update_idletasks()
            content = workspace.results.get("1.0", "end-1c")
            return int(not content.strip() or any(issue["level"] == "error" for issue in findings))
        finally:
            root.destroy()
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
