# backup-pg.ps1 — 每日 pg_dump 备份（在线一致，不依赖 gbrain 维护任务）
# 用法： powershell -ExecutionPolicy Bypass -File scripts\backup-pg.ps1 [-Keep 14]
param([int]$Keep = 14)
$ErrorActionPreference = 'Continue'
$ROOT = Split-Path -Parent $PSScriptRoot
$BIN  = Join-Path $ROOT 'pg\bin'
$BAK  = Join-Path $ROOT 'backups'
$LOG  = Join-Path $ROOT 'logs\backup.log'
New-Item -ItemType Directory -Force -Path $BAK, (Join-Path $ROOT 'logs') | Out-Null

function Log($m) { Add-Content -Path $LOG -Value ("[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $m) -Encoding UTF8 }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$file  = Join-Path $BAK "gbrain-$stamp.dump"

& "$BIN\pg_dump.exe" -h 127.0.0.1 -p 5433 -U huahua_admin -Fc -f $file gbrain 2>> $LOG
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $file)) { Log "FAIL pg_dump exit=$LASTEXITCODE"; exit 1 }

$size = (Get-Item $file).Length
# 校验：pg_restore -l 能列出对象
$entries = ((& "$BIN\pg_restore.exe" -l $file 2>$null) | Measure-Object).Count
if ($LASTEXITCODE -ne 0 -or $entries -lt 10) { Log "FAIL verify dump entries=$entries"; exit 1 }
Log "OK backup $file size=$size entries=$entries"

# 轮转：只保留最近 $Keep 份
Get-ChildItem $BAK -Filter 'gbrain-*.dump' -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime -Descending | Select-Object -Skip $Keep |
  ForEach-Object { Remove-Item $_.FullName -Force; Log "PRUNE $($_.Name)" }
exit 0
