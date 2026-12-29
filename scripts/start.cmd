@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.." || exit /b 1
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m src.studio
) else (
  python -m src.studio
)
if errorlevel 1 (
  echo 请安装包含 Tk 的 Python 3.10 或更高版本，详见 docs\USAGE.md。
  pause
  exit /b 1
)
