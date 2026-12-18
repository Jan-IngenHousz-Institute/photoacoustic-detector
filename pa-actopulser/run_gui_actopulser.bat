@echo off
rem Photoacoustic detector GUI with the ActoPulser controls (channel, LED current, duty).
rem Uses the GUI's own Python environment, ..\pc-gui\.venv.
setlocal
cd /d "%~dp0"
set "PY=..\pc-gui\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo The GUI's Python environment is missing. Create it with:
    echo     py -m venv ..\pc-gui\.venv
    echo     ..\pc-gui\.venv\Scripts\python.exe -m pip install -r ..\pc-gui\requirements.txt
    pause
    exit /b 1
)
"%PY%" pa_gui_actopulser.py %*
if errorlevel 1 pause
