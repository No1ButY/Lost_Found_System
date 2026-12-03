@echo off
setlocal
chcp 65001 >nul
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -PrepareIfNeeded %*
if errorlevel 1 (
 echo 启动未完成，请查看上方原因和 runtime 中的日志。
 if not defined SHIGUANG_NO_PAUSE pause
 exit /b 1
)
exit /b 0
