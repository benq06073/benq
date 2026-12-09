# Backup local BENQ data that Git does not track: .env, SQLite DB, media/
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\backup_local_data.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$Dest = Join-Path $Root "backups\$Stamp"

New-Item -ItemType Directory -Path $Dest -Force | Out-Null

function Copy-IfExists($src, $destName) {
  $full = Join-Path $Root $src
  if (-not (Test-Path $full)) {
    Write-Host "skip (missing): $src"
    return
  }
  $target = Join-Path $Dest $destName
  if (Test-Path $full -PathType Container) {
    Copy-Item -Path $full -Destination $target -Recurse -Force
  } else {
    Copy-Item -Path $full -Destination $target -Force
  }
  Write-Host "ok: $src"
}

Copy-IfExists ".env" ".env"
Copy-IfExists "db.sqlite3" "db.sqlite3"
Copy-IfExists "media" "media"

# Small manifest for restore
@"
created=$Stamp
source=$Root
contains=.env, db.sqlite3, media/
restore=copy these back into the project root (stop the server first)
"@ | Set-Content -Path (Join-Path $Dest "README.txt") -Encoding UTF8

Write-Host ""
Write-Host "Backup saved to:"
Write-Host $Dest
