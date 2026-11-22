# MAST Workspace

MAST is a workspace starter and configuration doctor for projects using OpenCode. Check a configuration before loading it and add two project-scoped guides for onboarding and session handoff.

## Check a configuration

Use **MASTWorkspace.exe** for the Windows desktop app. Choose `opencode.json` or `opencode.jsonc` to review syntax and selected legacy registrations. The desktop app reads the selected file and displays findings locally.

From a source checkout, the Python command works offline and has no third-party dependencies.

```powershell
python mcp_servers/mcp_doctor.py --config "C:\projects\my-app\opencode.jsonc"
python mcp_servers/mcp_doctor.py --config "C:\projects\my-app\opencode.jsonc" --json
```

The doctor reports syntax errors, selected legacy configuration fields, and old MAST registrations. An exit code of 1 indicates an unreadable or malformed config. A result with zero findings covers the checks implemented here.

## Install the starter guides

From PowerShell, preview the changes to a project that already exists. Add `-Apply` to write the two guide files.

```powershell
.\install.ps1 -ProjectPath "C:\projects\my-app"
.\install.ps1 -ProjectPath "C:\projects\my-app" -Apply
```

The installer writes `workspace-guide` and `session-handoff` under the chosen project's `.opencode/skills/`. An identical installation is a no-op. A different guide already in place is a conflict and stops the install. Read the [OpenCode skills reference](https://opencode.ai/docs/skills/) for discovery rules.

## Build the Windows EXE

In a Windows x64 Python 3.11 virtual environment with Tk available:

```powershell
python -m pip install pyinstaller==6.22.3
.\scripts\build-windows.ps1
```

The unsigned preview is written to `build/windows/MASTWorkspace.exe`.

## Historical components

Earlier bridge scripts, model catalogs, demonstration material, and [plugin metadata](plugin/README.md) remain as reference. The supported workspace starter only installs the two guides listed above. Existing installations may have legacy registrations that can be identified by the configuration doctor.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [License](LICENSE)
