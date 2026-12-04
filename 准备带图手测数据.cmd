@echo off
setlocal
chcp 65001 >nul
"%~dp0.venv\Scripts\python.exe" -X utf8 -B "%~dp0scripts\seed_manual_cases.py" %*
if errorlevel 1 (
 echo 带图手测数据准备失败，请检查上方提示。原有数据不会被重置。
 if not defined SHIGUANG_NO_PAUSE pause
 exit /b 1
)
if not defined SHIGUANG_NO_PAUSE pause
exit /b 0
