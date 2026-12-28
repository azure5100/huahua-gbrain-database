# status-pg.ps1 — 查看 PostgreSQL 实例状态（端口 5433）
$ROOT = Split-Path -Parent $PSScriptRoot
& (Join-Path $ROOT 'pg\bin\pg_isready.exe') -h 127.0.0.1 -p 5433
exit $LASTEXITCODE
