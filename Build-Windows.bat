@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHON=.venv-build\Scripts\python.exe"

if not defined MAKENSIS set "MAKENSIS=%ProgramFiles(x86)%\NSIS\makensis.exe"
if not exist "%MAKENSIS%" (
    where makensis.exe >nul 2>&1 || goto :missing_nsis
    set "MAKENSIS=makensis.exe"
)

echo [1/3] Preparing a local Python 3.11 x64 environment...
if exist "%PYTHON%" goto :verify
where uv.exe >nul 2>&1
if not errorlevel 1 (
    uv venv --python 3.11 --seed .venv-build || goto :failed
    goto :verify
)
where py.exe >nul 2>&1
if not errorlevel 1 (
    py -3.11 -m venv .venv-build || goto :missing_python
    goto :verify
)
where python.exe >nul 2>&1 || goto :missing_python
python -m venv .venv-build || goto :missing_python

:verify
"%PYTHON%" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) and sys.maxsize > 2**32 else 1)" || goto :missing_python
echo [2/3] Installing and checking build dependencies...
"%PYTHON%" -m pip install --disable-pip-version-check -r requirements-dev.txt || goto :failed
"%PYTHON%" -m pip check || goto :failed
echo [3/3] Testing and packaging BLEACH iXBRL...
call packaging\build_all.bat || goto :failed
echo Setup and checksum are in "%CD%\installer".
popd
if /i not "%~1"=="--no-pause" pause
exit /b 0

:missing_nsis
echo Install NSIS 3 from https://nsis.sourceforge.io/Download or set MAKENSIS to makensis.exe.
goto :failed

:missing_python
echo Install Python 3.11 x64 with the Windows launcher, or install uv.
echo If .venv-build was created with another version, rename that folder before retrying.

:failed
echo Build failed. See the message above.
popd
if /i not "%~1"=="--no-pause" pause
exit /b 1
