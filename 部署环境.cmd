@echo off
setlocal
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\deploy.ps1" -Start %*
set "DEPLOY_EXIT=%ERRORLEVEL%"
if not defined SHIGUANG_NO_PAUSE pause
exit /b %DEPLOY_EXIT%
