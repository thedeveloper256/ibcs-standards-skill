#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$Target = ".opencode/skills/ibcs-standards",
    [switch]$Global,
    [switch]$Force,
    [string]$Ref = $(if ($env:IBCS_SKILL_REF) { $env:IBCS_SKILL_REF } else { "main" })
)

$ErrorActionPreference = "Stop"
$repo = "thedeveloper256/ibcs-standards-skill"

if (-not $Ref) {
    throw "The -Ref value (or IBCS_SKILL_REF) cannot be empty."
}
if ($Ref -cnotmatch '^[A-Za-z0-9._/-]+\z' -or $Ref.Contains('..')) {
    throw "Invalid ref '$Ref'. Use a branch, tag, or commit SHA (letters, digits, '.', '_', '/', '-'; no '..')."
}

if ($Global) {
    $Target = Join-Path $HOME ".config/opencode/skills/ibcs-standards"
}

# -Force deletes the target, so only a folder named exactly ibcs-standards may be used.
$targetLeaf = ($Target.TrimEnd([char[]]@('\', '/')) -split '[\\/]')[-1]
if ($targetLeaf -cne "ibcs-standards") {
    throw "Target folder must be named ibcs-standards"
}

$tempBase = if ($env:TEMP) { $env:TEMP } else { [System.IO.Path]::GetTempPath() }
$tempRoot = Join-Path $tempBase ("ibcs-standards-skill-" + [guid]::NewGuid().ToString("N"))
$archive = Join-Path $tempRoot "ibcs-standards-skill.zip"

New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null

try {
    Invoke-WebRequest -Uri "https://github.com/$repo/archive/$Ref.zip" -OutFile $archive
    Expand-Archive -Path $archive -DestinationPath $tempRoot -Force

    $sourceRoot = Get-ChildItem $tempRoot -Directory | Select-Object -First 1
    if (-not $sourceRoot) {
        throw "The downloaded archive is empty."
    }

    $source = Join-Path $sourceRoot.FullName ".opencode/skills/ibcs-standards"
    if (-not (Test-Path $source)) {
        throw "The skill folder was not found in the downloaded archive."
    }

    if (Test-Path $Target) {
        if (-not $Force) {
            throw "Target already exists: $Target. Re-run with -Force to replace it."
        }
        Remove-Item $Target -Recurse -Force
    }

    $parent = Split-Path -Parent $Target
    if ($parent) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }

    Copy-Item $source $Target -Recurse
    Write-Host "Installed the IBCS skill to $Target"
}
finally {
    if (Test-Path $tempRoot) { Remove-Item $tempRoot -Recurse -Force }
}
