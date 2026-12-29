@echo off
chcp 65001 >nul
title huahua-gbrain - 停止数据库
echo 停止 huahua-gbrain-database (PostgreSQL 5433)...
"C:\Program Files\nodejs\node.exe" "E:\huahua-gbrain-database\tools\gbrain-ctl.mjs" stop
echo.
pause
