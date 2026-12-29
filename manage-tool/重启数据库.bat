@echo off
chcp 65001 >nul
title huahua-gbrain - 重启数据库
"C:\Program Files\nodejs\node.exe" "E:\huahua-gbrain-database\tools\gbrain-ctl.mjs" restart
echo.
pause
