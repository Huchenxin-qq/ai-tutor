# Push the local repository to Gitee.
# Usage:
#   1. Create an empty repository on gitee.com (do NOT initialize README).
#   2. Copy the HTTPS URL.
#   3. Run:
#        powershell -NoProfile -ExecutionPolicy Bypass -File .\push-to-gitee.ps1 -RemoteUrl "https://gitee.com/USER/ai-tutor.git"
#
# Keep this file ASCII-only: Windows PowerShell 5.1 reads BOM-less UTF-8 as ANSI.

param(
    [Parameter(Mandatory = $true)][string]$RemoteUrl,
    [string]$Branch = "main"
)

$ErrorActionPreference = "Stop"

if (-not (git rev-parse --is-inside-work-tree 2>$null)) {
    throw "Not a git repository."
}

$existing = git remote 2>$null
if ($existing -contains "origin") {
    git remote remove origin
}
git remote add origin $RemoteUrl

Write-Host "remote: $RemoteUrl"
git push -u origin $Branch
if ($LASTEXITCODE -ne 0) {
    throw "Push failed with exit code $LASTEXITCODE"
}
Write-Host "Done. Open the repository page and copy its URL into the report."
