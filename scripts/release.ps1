param(
    [ValidateSet("patch", "minor", "major")]
    [string]$Bump = "patch",
    [switch]$Push
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$versionPath = Join-Path $projectRoot "VERSION"
$version = (Get-Content -LiteralPath $versionPath -Raw).Trim()

if ($version -notmatch '^(\d+)\.(\d+)\.(\d+)$') {
    throw "VERSION deve estar no formato MAJOR.MINOR.PATCH, por exemplo 1.0.2."
}

$major = [int]$Matches[1]
$minor = [int]$Matches[2]
$patch = [int]$Matches[3]

switch ($Bump) {
    "major" { $major++; $minor = 0; $patch = 0 }
    "minor" { $minor++; $patch = 0 }
    "patch" { $patch++ }
}

$newVersion = "$major.$minor.$patch"
Set-Content -LiteralPath $versionPath -Value $newVersion -NoNewline -Encoding utf8

git add VERSION
git commit -m "Release v$newVersion"
git tag -a "v$newVersion" -m "Release v$newVersion"

if ($Push) {
    git push origin main
    git push origin "v$newVersion"
}

Write-Host "Release criada: v$newVersion"
