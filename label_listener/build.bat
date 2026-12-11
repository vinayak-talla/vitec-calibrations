@echo off
REM Builds dist\label_listener.exe and Output\LabelListenerInstaller-<version>.exe.
REM Needs Python 3.13 (python.org) and Inno Setup 6 (jrsoftware.org). See README.md.
cd /d "%~dp0"
if not exist .venv (py -3.13 -m venv .venv || goto :error)
call .venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip || goto :error
pip install -r requirements.txt || goto :error
pyinstaller --noconfirm --clean --onefile --noconsole --name label_listener label_listener.py || goto :error
set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" set ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe
"%ISCC%" label_listener.iss || goto :error
echo.
echo Done: Output\ has the installer.
exit /b 0
:error
echo.
echo Build failed (see the messages above).
exit /b 1
