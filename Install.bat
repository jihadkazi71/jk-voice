@echo off
setlocal EnableExtensions
title JK Voice - Install
cd /d "%~dp0"
set "APP_DIR=%~dp0"
set "RUNTIME=%APP_DIR%runtime"
set "PY=%RUNTIME%\python.exe"
set "PYW=%RUNTIME%\pythonw.exe"
set "PYVER=3.12.10"
set "PYZIP=%TEMP%\python-%PYVER%-embed-amd64.zip"
set "PYURL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-embed-amd64.zip"

echo.
echo  ============================================
echo   JK Voice install hocche
echo   Bangla + English dictation, 100%% local
echo  ============================================
echo.

if exist "%PYW%" if exist "%APP_DIR%.installed" goto :launch

if not exist "%PY%" (
  echo [1/5] Portable Python %PYVER% download hocche ^(10 MB, ekbar-i^)...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri '%PYURL%' -OutFile '%PYZIP%'"
  if errorlevel 1 goto :fail_download
  echo [2/5] Python setup hocche...
  if not exist "%RUNTIME%" mkdir "%RUNTIME%"
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -Force -Path '%PYZIP%' -DestinationPath '%RUNTIME%'"
  if errorlevel 1 goto :fail_download
  del "%PYZIP%" >nul 2>&1
) else (
  echo [1/5] Python age thekei ache, skip.
  echo [2/5] Python setup skip.
)

rem Embeddable Python: enable site-packages and the app folder.
> "%RUNTIME%\python312._pth" echo python312.zip
>> "%RUNTIME%\python312._pth" echo .
>> "%RUNTIME%\python312._pth" echo Lib\site-packages
>> "%RUNTIME%\python312._pth" echo ..
>> "%RUNTIME%\python312._pth" echo import site

echo [3/5] Library install hocche ^(PySide6, TinyASR, mic, hotkey^)...
echo       Prothombar koyek minute lagte pare. Internet lagbe shudhu ekhon.
if not exist "%RUNTIME%\Scripts\pip.exe" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%TEMP%\get-pip.py'"
  if errorlevel 1 goto :fail_download
  "%PY%" "%TEMP%\get-pip.py" --no-warn-script-location
  if errorlevel 1 goto :fail_pip
)
"%PY%" -m pip install --no-warn-script-location -r "%APP_DIR%requirements.txt"
if errorlevel 1 goto :fail_pip

echo [4/5] Bangla + English voice model download hocche ^(pray 70 MB, ekbar-i^)...
"%PY%" -c "from pytinyasr import Model; Model.from_pretrained('bn', threads=4); Model.from_pretrained('en-es-it-pt', threads=4); print('Model ready')"
if errorlevel 1 echo       Model ekhon download hoy nai, app prothom chalu hole nije download korbe.

echo [5/5] Desktop shortcut ar autostart banano hocche...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\JK Voice.lnk'); $s.TargetPath='%PYW%'; $s.Arguments=[char]34+'%APP_DIR%run.py'+[char]34; $s.WorkingDirectory='%APP_DIR%'; $s.IconLocation='%APP_DIR%assets\jk-voice.ico'; $s.Description='JK Voice - Bangla + English dictation'; $s.Save()"
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v KataDictate /f >nul 2>&1
del "%USERPROFILE%\Desktop\Kata Dictate.lnk" >nul 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v JKVoice /t REG_SZ /d "\"%PYW%\" \"%APP_DIR%run.py\"" /f >nul
echo installed> "%APP_DIR%.installed"

:launch
echo.
echo  Install sesh. JK Voice chalu hocche...
echo  Hotkey: Ctrl+Windows press kore bolo, abar press korle lekha paste hobe.
echo  Tray icon-e (ghori-r pashe) settings pabe.
echo.
start "" "%PYW%" "%APP_DIR%run.py"
timeout /t 3 >nul
exit /b 0

:fail_download
echo.
echo  ERROR: Download hoy nai. Internet connection check kore abar Install.bat chalao.
pause
exit /b 1

:fail_pip
echo.
echo  ERROR: Library install fail. Uporer error ta screenshot niye pathao,
echo  othoba internet check kore abar Install.bat chalao.
pause
exit /b 1
