@echo off
chcp 65001 >nul
cd /d "%~dp0"
title huahua-gbrain 管理工具
echo ============================================
echo   huahua-gbrain 管理工具 - 启动
echo ============================================
echo.
echo [0/2] 检查管理面板是否已在运行...
netstat -ano | findstr ":8520 " | findstr LISTENING >nul
if %ERRORLEVEL% EQU 0 (
  echo 管理面板已在运行，直接打开浏览器 http://127.0.0.1:8520
  start "" "http://127.0.0.1:8520"
  timeout /t 2 >nul
  exit /b 0
)
echo [1/2] 确保数据库已启动 (127.0.0.1:5433)...
"C:\Program Files\nodejs\node.exe" "E:\huahua-gbrain-database\tools\gbrain-ctl.mjs" start
echo.
echo [2/2] 启动管理面板 (Streamlit, http://127.0.0.1:8520)...
start "" "http://127.0.0.1:8520"
"C:\Users\cosmo\AppData\Local\Programs\Python\Python312\Scripts\streamlit.exe" run "%~dp0app\Main.py" --server.port 8520 --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false --theme.base dark --theme.primaryColor "#6366f1" --theme.backgroundColor "#0f172a" --theme.secondaryBackgroundColor "#1e293b" --theme.textColor "#f8fafc"
pause
