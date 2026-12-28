# bootstrap-runtime.ps1 — 重建本项目运行环境（PG16 便携运行时 + pgvector）
# 说明：pg\bin、pg\lib、pg\share 是从本机 C:\Program Files\PostgreSQL\16 拷贝的运行时（不提交 git）。
# 换机时：先装 PostgreSQL 16，或自行准备同版本二进制到 pg\ 下，然后执行本脚本补齐矢量扩展。
$ROOT = Split-Path -Parent $PSScriptRoot
$PG_DIR = Join-Path $ROOT 'pg'
$SRC = 'C:\Program Files\PostgreSQL\16'
$TMP = Join-Path $ROOT '_tmp'

if (-not (Test-Path (Join-Path $PG_DIR 'bin\pg_ctl.exe'))) {
  Write-Host "copying PostgreSQL 16 runtime from $SRC ..."
  New-Item -ItemType Directory -Force -Path $PG_DIR | Out-Null
  foreach ($d in 'bin','lib','share') {
    Copy-Item -Recurse -Force (Join-Path $SRC $d) (Join-Path $PG_DIR $d)
  }
}

$vecDll = Join-Path $PG_DIR 'lib\vector.dll'
if (-not (Test-Path $vecDll)) {
  $zip = Join-Path $TMP 'vector-pg16.zip'
  if (-not (Test-Path $zip)) {
    New-Item -ItemType Directory -Force -Path $TMP | Out-Null
    $url = 'https://github.com/andreiramani/pgvector_pgsql_windows/releases/download/1.0.0/vector.v1.0.0-pg16.zip'
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
  }
  Expand-Archive -Path $zip -DestinationPath (Join-Path $TMP 'vector-pg16') -Force
  Copy-Item -Force (Join-Path $TMP 'vector-pg16\lib\vector.dll') (Join-Path $PG_DIR 'lib\vector.dll')
  Copy-Item -Force (Join-Path $TMP 'vector-pg16\share\extension\vector*') (Join-Path $PG_DIR 'share\extension\')
  Write-Host "pgvector installed"
}
Write-Host "runtime ready: $PG_DIR"
