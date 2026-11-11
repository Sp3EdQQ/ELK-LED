@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
    echo Pierwsze uruchomienie - instaluje potrzebne biblioteki, to potrwa chwile...
    python -m venv .venv
    if errorlevel 1 (
        echo Nie znaleziono Pythona. Zainstaluj go z https://www.python.org/downloads/
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 (
        echo Instalacja bibliotek nie powiodla sie.
        pause
        exit /b 1
    )
)

start "" ".venv\Scripts\pythonw.exe" ElkLED.pyw
