@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" -m fermentation_simulator.desktop
    exit /b
)
where pythonw.exe >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Open this folder in VS Code and choose Run Simulator.
    pause
    exit /b 1
)
start "" pythonw.exe -m fermentation_simulator.desktop
