@echo off
setlocal
cd /d "%~dp0.."
if not defined PYTHON set "PYTHON=python"
if not defined MAKENSIS set "MAKENSIS=%ProgramFiles(x86)%\NSIS\makensis.exe"
if not exist "%MAKENSIS%" set "MAKENSIS=makensis.exe"
if not exist installer mkdir installer
"%PYTHON%" -m pytest -q || exit /b 1
"%PYTHON%" -m PyInstaller --noconfirm --distpath dist\windows --workpath build\windows packaging\bleach_ixbrl.spec || exit /b 1
"%PYTHON%" packaging\notices.py || exit /b 1
start "" /wait "dist\windows\BLEACHiXBRL.exe" --self-test
if errorlevel 1 exit /b 1
"%PYTHON%" -c "from bleach_ixbrl.about import VERSION; print(VERSION)" > build\windows\version.txt || exit /b 1
set /p VERSION=<build\windows\version.txt
if not defined VERSION exit /b 1
"%MAKENSIS%" /V3 /INPUTCHARSET UTF8 /DAPP_VERSION=%VERSION% packaging\bleach_ixbrl.nsi || exit /b 1
echo Created installer\BLEACHiXBRL-%VERSION%-Setup.exe
