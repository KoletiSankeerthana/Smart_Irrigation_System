# Safe non-destructive backup helper for KrishiJal PostgreSQL
param(
    [string]$BackupDir = ".\backups"
)

if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir | Out-Null
}

$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$outFile = Join-Path $BackupDir "krishijal_$stamp.dump"

if ($env:DATABASE_URL) {
    pg_dump --format=custom --no-owner --no-acl --file="$outFile" "$env:DATABASE_URL"
} else {
    pg_dump --format=custom --no-owner --no-acl --file="$outFile"
}

if ($LASTEXITCODE -ne 0) {
    throw "pg_dump failed with exit code $LASTEXITCODE"
}
Write-Host "PostgreSQL backup written to $outFile"
