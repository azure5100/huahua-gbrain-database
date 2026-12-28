# start-pg.ps1 — 启动本项目自带的 PostgreSQL 16 便携实例（端口 5433，数据目录 pg\data）
$ErrorActionPreference = 'Stop'
$ROOT = Split-Path -Parent $PSScriptRoot
$PGCTL = Join-Path $ROOT 'pg\bin\pg_ctl.exe'
$DATA  = Join-Path $ROOT 'pg\data'
$LOG   = Join-Path $ROOT 'logs\pg.log'

$isready = & (Join-Path $ROOT 'pg\bin\pg_isready.exe') -h 127.0.0.1 -p 5433 2>$null
if ($LASTEXITCODE -eq 0) {
  Write-Host "PostgreSQL already running on 127.0.0.1:5433"
  exit 0
}

& $PGCTL -D $DATA -l $LOG -o "-p 5433" start
if ($LASTEXITCODE -ne 0) { Write-Error "pg_ctl start failed (see $LOG)"; exit 1 }
Start-Sleep -Seconds 1
& (Join-Path $ROOT 'pg\bin\pg_isready.exe') -h 127.0.0.1 -p 5433
exit $LASTEXITCODE
