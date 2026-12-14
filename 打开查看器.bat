@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if not errorlevel 1 (
  python viewer.py
  goto :eof
)

where py >nul 2>nul
if not errorlevel 1 (
  py -3 viewer.py
  goto :eof
)

echo [字心] 未找到 Python，请先安装 Python 3 并加入 PATH。
pause
