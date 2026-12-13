# Build the C memory module: try gcc, then clang, then the bundled clang.
# Keep this file ASCII-only: Windows PowerShell 5.1 reads BOM-less UTF-8 as ANSI.
$ErrorActionPreference = "Stop"

$cc = $null
foreach ($name in @("gcc", "clang")) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) { $cc = $cmd.Source; break }
}
if (-not $cc) {
    $fallback = "C:\Users\Public\NUAAProgEnv\msys64\clang64\bin\clang.exe"
    if (Test-Path $fallback) { $cc = $fallback }
}
if (-not $cc) { throw "No C compiler found. Install gcc or clang first." }

$src = Join-Path $PSScriptRoot "memory\mem.c"
$out = Join-Path $PSScriptRoot "memory\mem.exe"
& $cc -std=c99 -Wall -Wextra -O2 -o $out $src
if ($LASTEXITCODE -ne 0) { throw "Compile failed with exit code $LASTEXITCODE" }
Write-Host "built: $out with $cc"
