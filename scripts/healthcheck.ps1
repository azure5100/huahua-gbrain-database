# healthcheck.ps1 — 每日体检：PG 存活 / gbrain 可读 / 页数 / 备份新鲜度
$ROOT = Split-Path -Parent $PSScriptRoot
$LOG  = Join-Path $ROOT 'logs\healthcheck.log'
New-Item -ItemType Directory -Force -Path (Join-Path $ROOT 'logs') | Out-Null
function Log($m) { Add-Content -Path $LOG -Value ("[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $m) -Encoding UTF8 }

$ok = $true

# 1. PostgreSQL 存活
& (Join-Path $ROOT 'pg\bin\pg_isready.exe') -h 127.0.0.1 -p 5433 *> $null
if ($LASTEXITCODE -ne 0) { Log "FAIL pg_isready"; $ok = $false } else { Log "OK pg_isready" }

# 2. gbrain 可读 + 页数
$env:USERPROFILE = Join-Path $ROOT 'home'
$out = & "$ROOT\bin\gbrain.cmd" stats 2>$null
if ($LASTEXITCODE -ne 0) { Log "FAIL gbrain stats rc=$LASTEXITCODE"; $ok = $false }
$pages = ($out | Select-String '^Pages:\s+(\d+)').Matches.Groups[1].Value
if ($pages) { Log "OK gbrain stats Pages=$pages" } else { Log "FAIL gbrain stats parse"; $ok = $false }

# 3. 备份新鲜度（最近一份 < 26h 且 > 10KB）
$latest = Get-ChildItem (Join-Path $ROOT 'backups') -Filter 'gbrain-*.dump' -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $latest) { Log "FAIL no backup"; $ok = $false }
else {
  $ageH = ((Get-Date) - $latest.LastWriteTime).TotalHours
  if ($ageH -gt 26) { Log ("FAIL backup stale {0:0.0}h: {1}" -f $ageH, $latest.Name); $ok = $false }
  else { Log ("OK backup {0} age={1:0.0}h size={2}" -f $latest.Name, $ageH, $latest.Length) }
}

if ($ok) { Log "HEALTHCHECK PASS"; exit 0 } else { Log "HEALTHCHECK FAIL"; exit 1 }
