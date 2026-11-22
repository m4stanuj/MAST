param([Parameter(Mandatory)][string]$Executable)

$ErrorActionPreference = 'Stop'
$binary = (Resolve-Path -LiteralPath $Executable).Path
$fixture = Join-Path ([IO.Path]::GetTempPath()) "MAST doctor $([guid]::NewGuid()).jsonc"
function Assert-Check([string]$Mode, [int]$ExpectedCode) {
    $process = Start-Process -FilePath $binary -ArgumentList @($Mode, ('"' + $fixture + '"')) -WindowStyle Hidden -PassThru
    try {
        if (-not $process.WaitForExit(30000)) {
            $process.Kill()
            throw "Packaged doctor timed out in $Mode."
        }
        if ($process.ExitCode -ne $ExpectedCode) {
            throw "Expected exit $ExpectedCode in $Mode. Received $($process.ExitCode)."
        }
    }
    finally { $process.Dispose() }
}

try {
    [IO.File]::WriteAllText($fixture, '{ "mcp": {}, /* fixture */ }')
    $before = (Get-FileHash -LiteralPath $fixture).Hash
    Assert-Check '--check' 0
    Assert-Check '--ui-smoke' 0
    if ((Get-FileHash -LiteralPath $fixture).Hash -ne $before) {
        throw 'The configuration changed during inspection.'
    }
    [IO.File]::WriteAllText($fixture, '{')
    Assert-Check '--check' 1
    Write-Host 'Packaged desktop UI, offline JSONC check, and malformed-input rejection passed.'
}
finally {
    if (Test-Path -LiteralPath $fixture -PathType Leaf) { Remove-Item -LiteralPath $fixture }
}
