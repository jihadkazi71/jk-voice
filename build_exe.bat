@echo off
setlocal
cd /d "%~dp0"
echo JKVoice.exe build hocche (Windows-ei build hobe)...
python -m pip install --upgrade pyinstaller==6.22.3
if errorlevel 1 goto :fail
python -m pip install -r requirements.txt
if errorlevel 1 goto :fail
python run.py --selftest
if errorlevel 1 goto :fail
python -m PyInstaller --noconfirm JKVoice.spec
if errorlevel 1 goto :fail
echo.
echo Build sesh: dist\JKVoice\JKVoice.exe
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
  echo Installer build hocche...
  "%ISCC%" installer\JKVoice.iss
  if errorlevel 1 goto :fail
  echo Installer sesh: installer\output\JK-Voice-Setup.exe
) else (
  echo Inno Setup nai, installer skip. Portable folder: dist\JKVoice
)
pause
exit /b 0
:fail
echo BUILD FAIL. Uporer error dekho.
pause
exit /b 1
