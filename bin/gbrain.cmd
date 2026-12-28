@echo off
rem ============================================================================
rem huahua-gbrain-database -- PostgreSQL-backed gbrain wrapper.
rem Same CLI commands as gbrain (get / put / query / link / embed / stats ...).
rem Usage:
rem   E:\huahua-gbrain-database\bin\gbrain.cmd stats
rem   E:\huahua-gbrain-database\bin\gbrain.cmd get on-device-local-llm-hub
rem It only overrides USERPROFILE to this project's isolated home
rem (home\.gbrain\config.json -> PostgreSQL on 127.0.0.1:5433).
rem The default gbrain (~/.gbrain -> PGLite) is untouched (observation period).
rem ============================================================================
setlocal
set "USERPROFILE=E:\huahua-gbrain-database\home"
"C:\Users\cosmo\.bun\bin\gbrain.exe" %*
exit /b %errorlevel%
