param(
    [string]$Python = 'python',
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '..\build\windows')
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$platform = & $Python -c 'import sysconfig; print(sysconfig.get_platform())'
if ($LASTEXITCODE -ne 0 -or $platform -ne 'win-amd64') {
    throw 'Use a Windows x64 Python interpreter.'
}
New-Item -ItemType Directory -Path $output -Force | Out-Null
$entrypoint = Join-Path $PSScriptRoot 'mast_workspace.py'
$options = @(
    '-m', 'PyInstaller', '--noconfirm', '--onefile', '--windowed', '--noupx',
    '--name', 'MASTWorkspace', '--paths', $repo,
    '--specpath', $output, '--distpath', $output,
    '--workpath', (Join-Path $output 'work'), $entrypoint
)
& $Python @options
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE." }
