[CmdletBinding()]
param(
    [string]$ProjectPath = (Get-Location).Path,
    [switch]$Apply
)

$ErrorActionPreference = 'Stop'

if ($Apply -and -not $PSBoundParameters.ContainsKey('ProjectPath')) {
    throw 'Pass -ProjectPath explicitly when applying the skill setup.'
}

function Get-PlainItem {
    param([string]$Path)

    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Links and junctions are unsupported in the skill destination: $Path"
    }
    return $item
}

function Assert-DirectoryPath {
    param([string]$Path)

    $item = Get-PlainItem $Path
    if ($item -and -not $item.PSIsContainer) {
        throw "Expected a directory at $Path."
    }
}

$project = Get-Item -LiteralPath $ProjectPath -Force
if ($project.PSProvider.Name -ne 'FileSystem' -or -not $project.PSIsContainer) {
    throw 'Choose an existing project directory on the filesystem.'
}
# Resolve all existing ancestors too, so a redirected project path cannot silently write elsewhere.
for ($directory = $project; $directory; $directory = $directory.Parent) {
    Assert-DirectoryPath $directory.FullName
}

$openCode = Join-Path $project.FullName '.opencode'
$skillsDestination = Join-Path $openCode 'skills'
Assert-DirectoryPath $openCode
Assert-DirectoryPath $skillsDestination

$plan = foreach ($name in @('workspace-guide', 'session-handoff')) {
    $skillDirectory = Join-Path $skillsDestination $name
    $source = Join-Path (Join-Path $PSScriptRoot "skills/$name") 'SKILL.md'
    $destination = Join-Path $skillDirectory 'SKILL.md'
    Assert-DirectoryPath $skillDirectory

    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Missing starter skill $name."
    }

    $existing = Get-PlainItem $destination
    $action = 'Add'
    if ($existing) {
        if ($existing.PSIsContainer -or
            (Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $destination).Hash) {
            $action = 'Conflict'
        } else {
            $action = 'Already installed'
        }
    }

    [pscustomobject]@{
        Action = $action
        Source = $source
        Directory = $skillDirectory
        Destination = $destination
    }
}

foreach ($item in $plan) {
    Write-Host ("{0}  {1}" -f $item.Action, $item.Destination)
}

if (-not $Apply) {
    Write-Host 'Preview only. Pass -Apply with -ProjectPath to install the two skills.'
    return
}

if ($plan.Action -contains 'Conflict') {
    throw 'An existing skill differs from the starter copy. Resolve the listed conflict before applying.'
}

foreach ($item in $plan) {
    if ($item.Action -ne 'Add') { continue }

    foreach ($directory in @($openCode, $skillsDestination, $item.Directory)) {
        Assert-DirectoryPath $directory
        [void][IO.Directory]::CreateDirectory($directory)
    }

    # Stage in the same directory and rename without replacing an existing file.
    $tempPath = Join-Path $item.Directory ('.mast-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        [IO.File]::Copy($item.Source, $tempPath, $false)
        [IO.File]::Move($tempPath, $item.Destination)
    }
    finally {
        if ([IO.File]::Exists($tempPath)) { [IO.File]::Delete($tempPath) }
    }
}

Write-Host 'MAST starter skills are ready in this project.'
