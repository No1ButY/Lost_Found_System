@echo off
setlocal
chcp 65001 >nul
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\prepare_model.ps1" %*
set "MODEL_EXIT=%ERRORLEVEL%"
if not defined SHIGUANG_NO_PAUSE pause
exit /b %MODEL_EXIT%
