@echo off
chcp 65001 >nul
title huahua-gbrain - 备份数据库
echo 备份 huahua-gbrain-database (pg_dump -Fc)...
"C:\Program Files\nodejs\node.exe" "E:\huahua-gbrain-database\tools\gbrain-ctl.mjs" backup
echo.
pause
