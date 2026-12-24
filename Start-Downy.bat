@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\python.exe" (
  echo Missing Downy runtime. See README.md to build it.
  pause
  exit /b 1
)
set "PATH=%~dp0runtime\bin;%SystemRoot%\System32;%SystemRoot%"
"runtime\python.exe" -B server.py --open
if errorlevel 1 pause
