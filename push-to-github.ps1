# Push the local repository to GitHub as a mirror (keeps Gitee "origin").
# Usage:
#   1. Create an EMPTY repository on github.com (do NOT initialize README / .gitignore / license).
#   2. Run:
#        powershell -NoProfile -ExecutionPolicy Bypass -File .\push-to-github.ps1 -RemoteUrl "https://github.com/USER/ai-tutor.git"
#
# Keep this file ASCII-only: Windows PowerShell 5.1 reads BOM-less UTF-8 as ANSI.

param(
    [Parameter(Mandatory = $true)][string]$RemoteUrl,
    [string]$Branch = "main",
    [string]$RemoteName = "github"
)

$ErrorActionPreference = "Stop"

if (-not (git rev-parse --is-inside-work-tree 2>$null)) {
    throw "Not a git repository."
}

$existing = git remote 2>$null
if ($existing -contains $RemoteName) {
    git remote set-url $RemoteName $RemoteUrl
} else {
    git remote add $RemoteName $RemoteUrl
}

git push -u $RemoteName $Branch
if ($LASTEXITCODE -ne 0) { throw "git push failed; check your GitHub login / PAT." }

$local = (git rev-parse HEAD).Trim()
$remote = (git ls-remote $RemoteName "refs/heads/$Branch" | Select-Object -First 1)
Write-Host ("local  HEAD: " + $local)
Write-Host ("remote ref : " + $remote)
