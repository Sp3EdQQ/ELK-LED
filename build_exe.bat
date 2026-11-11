@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || exit /b 1
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || exit /b 1
)

".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q pyinstaller || exit /b 1
".venv\Scripts\python.exe" -c "from elkled.graphics import make_icon; make_icon(256).save('elkled.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])" || exit /b 1

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name ElkLED --icon elkled.ico ^
    --collect-all customtkinter ^
    --collect-submodules bleak ^
    --collect-all winrt ^
    --collect-all tuya_sharing ^
    --collect-submodules tinytuya ^
    --collect-submodules qrcode ^
    --collect-submodules pystray ^
    ElkLED.pyw || exit /b 1

echo.
echo Gotowe: dist\ElkLED.exe
