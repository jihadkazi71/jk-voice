@echo off
title JK Voice
cd /d "%~dp0"
if exist "%~dp0runtime\pythonw.exe" (
  start "" "%~dp0runtime\pythonw.exe" "%~dp0run.py"
) else (
  echo Age Install.bat chalao, tarpor eta.
  pause
)
