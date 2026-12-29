@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.." || exit /b 1
set "EXTRAS=asr,browser"
if /i "%~1"=="--gpu" goto gpu
if /i "%~1"=="--standard" goto setup
echo Pipeline Digest ^| 依赖将安装到项目目录的 .venv 中。
echo [1] 音视频、字幕与浏览器支持，包含 CPU 转写。
echo [2] 在普通版基础上安装 CUDA 12 运行库，需要兼容的 NVIDIA 驱动。
echo [3] 退出。示例和字幕导入不需要安装额外依赖。
choice /C 123 /N /M "请选择 1、2 或 3 "
if errorlevel 3 exit /b 0
if errorlevel 2 goto gpu
goto setup

:gpu
set "EXTRAS=asr,browser,cuda"

:setup
if exist ".venv\Scripts\python.exe" goto install
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 goto failed
python -m venv .venv
if errorlevel 1 goto failed

:install
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if errorlevel 1 ".venv\Scripts\python.exe" -m ensurepip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install ".[%EXTRAS%]"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m src.pipeline --doctor
if errorlevel 1 goto failed
echo 安装完成。双击 scripts\start.cmd 打开录音笔记。
if "%~1"=="" pause
exit /b 0

:failed
echo 安装未完成。请检查 Python 版本和 docs\USAGE.md 中的安装说明。
if "%~1"=="" pause
exit /b 1
