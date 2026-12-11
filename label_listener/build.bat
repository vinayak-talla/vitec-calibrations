@echo off
setlocal
REM Builds dist\label_listener.exe and Output\LabelListenerInstaller-<version>.exe.
REM Installs Python 3.13 and Inno Setup with winget if they are missing. See README.md.
cd /d "%~dp0"
set "PF86=%ProgramFiles(x86)%"

REM ---- Python 3.13 ----
call :find_python
if defined PYTHON goto :have_python
echo Python 3.13 not found. Installing it with winget...
call :winget_install Python.Python.3.13
call :find_python
if defined PYTHON goto :have_python
echo.
echo Python 3.13 could not be installed or found.
echo Install it from https://www.python.org/downloads/ and run build.bat again.
goto :error
:have_python
echo Using Python: "%PYTHON%"

REM ---- Inno Setup ----
call :find_iscc
if defined ISCC goto :have_iscc
echo Inno Setup not found. Installing it with winget...
call :winget_install JRSoftware.InnoSetup
call :find_iscc
if defined ISCC goto :have_iscc
echo.
echo Inno Setup could not be installed or found.
echo Install it from https://jrsoftware.org/isdl.php and run build.bat again.
goto :error
:have_iscc
echo Using Inno Setup: "%ISCC%"

REM ---- Build ----
if not exist .venv\Scripts\python.exe "%PYTHON%" -m venv .venv || goto :error
call .venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip || goto :error
pip install -r requirements.txt || goto :error
pyinstaller --noconfirm --clean --onefile --noconsole --name label_listener label_listener.py || goto :error
"%ISCC%" label_listener.iss || goto :error
echo.
echo Done: the installer is in the Output folder.
pause
exit /b 0

:error
echo.
echo Build failed - see the messages above.
pause
exit /b 1

REM ---- Helpers ----
:find_python
REM Sets PYTHON to the full path of python.exe 3.13, or leaves it empty.
set "PYTHON="
for %%P in ("%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "%ProgramFiles%\Python313\python.exe" "%LOCALAPPDATA%\Python\pythoncore-3.13-64\python.exe") do if exist "%%~P" set "PYTHON=%%~P"
if defined PYTHON exit /b 0
REM Ask the py launcher last; no input, so it can't stop to offer an install.
for /f "delims=" %%I in ('py -3.13 -c "import sys; print(sys.executable)" 2^>nul ^<nul') do set "PYTHON=%%I"
exit /b 0

:find_iscc
REM Sets ISCC to the full path of the Inno Setup compiler, or leaves it empty.
set "ISCC="
for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if defined ISCC exit /b 0
for /d %%D in ("%PF86%\Inno Setup *" "%ProgramFiles%\Inno Setup *" "%LOCALAPPDATA%\Programs\Inno Setup *") do if exist "%%~D\ISCC.exe" set "ISCC=%%~D\ISCC.exe"
exit /b 0

:winget_install
REM Installs a winget package by id. Failures are reported by the caller's re-check.
where winget >nul 2>&1
if errorlevel 1 (
  echo winget is not available on this PC.
  exit /b 1
)
winget install --id %1 --exact --source winget --accept-package-agreements --accept-source-agreements
exit /b 0
