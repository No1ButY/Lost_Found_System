@echo off
setlocal
chcp 65001 >nul
"%~dp0.venv\Scripts\python.exe" -X utf8 -B "%~dp0scripts\seed_demo.py" %*
if errorlevel 1 (
 echo 测试数据准备失败，请先启动系统并检查上方原因。
 if not defined SHIGUANG_NO_PAUSE pause
 exit /b 1
)
if not defined SHIGUANG_NO_PAUSE pause
exit /b 0
