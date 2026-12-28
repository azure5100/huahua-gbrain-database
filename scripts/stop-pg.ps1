# stop-pg.ps1 — 优雅停止本项目的 PostgreSQL 16 实例
$ROOT = Split-Path -Parent $PSScriptRoot
$PGCTL = Join-Path $ROOT 'pg\bin\pg_ctl.exe'
$DATA  = Join-Path $ROOT 'pg\data'
& $PGCTL -D $DATA -m fast stop
exit $LASTEXITCODE
