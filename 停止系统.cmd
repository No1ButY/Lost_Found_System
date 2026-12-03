@echo off
setlocal
chcp 65001 >nul
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop.ps1" %*
if errorlevel 1 (
 echo 停止未完成，请查看上方原因。
 if not defined SHIGUANG_NO_PAUSE pause
 exit /b 1
)
exit /b 0
