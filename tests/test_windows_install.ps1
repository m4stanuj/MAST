$ErrorActionPreference = 'Stop'

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

function Assert-Throws {
    param([scriptblock]$Run, [string]$Expected)
    $errorMessage = ''
    try { & $Run } catch { $errorMessage = $_.Exception.Message }
    Assert-True ($errorMessage -like "*$Expected*") "Expected failure mentioning $Expected. Received: $errorMessage"
}

$installer = Join-Path (Split-Path -Parent $PSScriptRoot) 'install.ps1'
$sourceSkills = Join-Path (Split-Path -Parent $PSScriptRoot) 'skills'
$temporaryDirectory = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$tempRoot = Join-Path $temporaryDirectory ('mast-skills-test-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($tempRoot)

try {
    $project = Join-Path $tempRoot 'project with spaces'
    [void][IO.Directory]::CreateDirectory($project)
    $settings = Join-Path $project 'opencode.jsonc'
    $original = '{"example":true}'
    [IO.File]::WriteAllText($settings, $original)

    Assert-Throws { & $installer -Apply } '-ProjectPath'
    & $installer -ProjectPath $project
    $openCode = Join-Path $project '.opencode'
    Assert-True (-not (Test-Path -LiteralPath $openCode)) 'Preview created files.'

    & $installer -ProjectPath $project -Apply
    $skills = Join-Path $openCode 'skills'
    $installed = @(Get-ChildItem -LiteralPath $skills -Recurse -File)
    Assert-True ($installed.Count -eq 2) 'Installer copied files outside the allowlist.'
    foreach ($name in @('workspace-guide', 'session-handoff')) {
        $skill = Join-Path (Join-Path $skills $name) 'SKILL.md'
        Assert-True ((Get-Content -LiteralPath $skill) -contains "name: $name") "Missing starter skill $name."
        $source = Join-Path (Join-Path $sourceSkills $name) 'SKILL.md'
        Assert-True ((Get-FileHash -LiteralPath $skill).Hash -eq (Get-FileHash -LiteralPath $source).Hash) "Changed starter skill $name."
    }

    $before = @($installed | ForEach-Object { $_.LastWriteTimeUtc.Ticks })
    & $installer -ProjectPath $project -Apply
    $after = @(Get-ChildItem -LiteralPath $skills -Recurse -File | ForEach-Object { $_.LastWriteTimeUtc.Ticks })
    Assert-True (($before -join ',') -eq ($after -join ',')) 'Re-running rewrote installed skills.'
    Assert-True ([IO.File]::ReadAllText($settings) -eq $original) 'Existing OpenCode config was modified.'

    $conflictProject = Join-Path $tempRoot 'conflict'
    $conflictPath = Join-Path $conflictProject '.opencode/skills/session-handoff'
    [void][IO.Directory]::CreateDirectory($conflictPath)
    $conflict = Join-Path $conflictPath 'SKILL.md'
    [IO.File]::WriteAllText($conflict, 'custom skill')
    Assert-Throws { & $installer -ProjectPath $conflictProject -Apply } 'existing skill differs'
    Assert-True ([IO.File]::ReadAllText($conflict) -eq 'custom skill') 'Conflict was overwritten.'
    $skipped = Join-Path $conflictProject '.opencode/skills/workspace-guide'
    Assert-True (-not (Test-Path -LiteralPath $skipped)) 'Conflict allowed a partial install.'

    if ($env:OS -eq 'Windows_NT') {
        $linkProject = Join-Path $tempRoot 'linked'
        $outside = Join-Path $tempRoot 'different-directory'
        [void][IO.Directory]::CreateDirectory($linkProject)
        [void][IO.Directory]::CreateDirectory($outside)
        $junctionPath = Join-Path $linkProject '.opencode'
        try {
            New-Item -ItemType Junction -Path $junctionPath -Target $outside | Out-Null
            Assert-Throws { & $installer -ProjectPath $linkProject -Apply } 'Links and junctions'
            Assert-True (@(Get-ChildItem -LiteralPath $outside -Force).Count -eq 0) 'Installer followed a junction.'
        }
        finally {
            if (Test-Path -LiteralPath $junctionPath) { [IO.Directory]::Delete($junctionPath) }
        }
    }
}
finally {
    $resolved = (Resolve-Path -LiteralPath $tempRoot).Path
    if ([IO.Path]::GetDirectoryName($resolved) -eq $temporaryDirectory.TrimEnd([IO.Path]::DirectorySeparatorChar) -and
        [IO.Path]::GetFileName($resolved) -like 'mast-skills-test-*') {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}

Write-Host 'MAST project starter smoke tests passed.'
