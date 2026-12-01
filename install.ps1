param(
    [string]$HostTarget = "auto",
    [string]$Profile = "core",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$RepoUrl = "https://github.com/m4stanuj/MAST.git"
$InstallDir = Join-Path $env:USERPROFILE ".mast-repo"

$PythonCmd = $null
foreach ($cand in @("python", "python3", "py")) {
    if (Get-Command $cand -ErrorAction SilentlyContinue) {
        $PythonCmd = $cand
        break
    }
}
if (-not $PythonCmd) {
    Write-Error "Python 3.9+ is required. Install Python and re-run."
    exit 1
}

$ScriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { "" }
if ($ScriptDir -and (Test-Path (Join-Path $ScriptDir "bootstrap.py"))) {
    $WorkDir = $ScriptDir
} else {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Error "git is required for remote installation."
        exit 1
    }
    if (Test-Path (Join-Path $InstallDir ".git")) {
        git -C $InstallDir pull --ff-only
    } else {
        git clone --depth 1 $RepoUrl $InstallDir
    }
    $WorkDir = $InstallDir
}

$BootstrapArgs = @((Join-Path $WorkDir "bootstrap.py"), "--host", $HostTarget, "--profile", $Profile)
if ($DryRun) { $BootstrapArgs += "--dry-run" }

& $PythonCmd @BootstrapArgs
exit $LASTEXITCODE
