"""Integracja z Windows: ikona w zasobniku, autostart i obsługa drugiej kopii programu."""
from __future__ import annotations

import ctypes
import sys
import threading
from pathlib import Path
from typing import Callable

APP_NAME = "ElkLED"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_MUTEX_NAME = "Local\\ElkLED_single_instance"
_SHOW_EVENT_NAME = "Local\\ElkLED_show"
_handles: list = []  # uchwyty muszą żyć do końca programu


def _kernel32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    k.CreateEventW.restype = ctypes.c_void_p
    k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    k.OpenEventW.restype = ctypes.c_void_p
    k.OpenEventW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
    k.SetEvent.argtypes = [ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.WaitForSingleObject.restype = ctypes.c_uint32
    return k


# ---------------------------------------------------------------- jedna kopia programu
def acquire_single_instance() -> bool:
    """True, jeśli to pierwsza uruchomiona kopia aplikacji."""
    try:
        k = _kernel32()
        handle = k.CreateMutexW(None, False, _MUTEX_NAME)
        _handles.append(handle)
        return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def signal_running_instance() -> bool:
    """Prosi działającą kopię o pokazanie okna. True, gdy się udało."""
    try:
        k = _kernel32()
        handle = k.OpenEventW(0x0002, False, _SHOW_EVENT_NAME)  # EVENT_MODIFY_STATE
        if not handle:
            return False
        k.SetEvent(handle)
        k.CloseHandle(handle)
        return True
    except Exception:
        return False


def listen_for_show_requests(callback: Callable[[], None]) -> None:
    """W tle czeka na sygnał od kolejnej kopii programu i wywołuje callback (z innego wątku!)."""
    try:
        k = _kernel32()
        handle = k.CreateEventW(None, False, False, _SHOW_EVENT_NAME)
        if not handle:
            return
        _handles.append(handle)
    except Exception:
        return

    def loop() -> None:
        while k.WaitForSingleObject(handle, 0xFFFFFFFF) == 0:
            callback()

    threading.Thread(target=loop, name="show-listener", daemon=True).start()


# ---------------------------------------------------------------- autostart
def autostart_command() -> str:
    if getattr(sys, "frozen", False):  # exe z PyInstallera
        return f'"{sys.executable}" --widget'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    script = Path(__file__).resolve().parent.parent / "ElkLED.pyw"
    return f'"{pythonw}" "{script}" --widget'


def autostart_enabled(key_path: str = RUN_KEY) -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled: bool, key_path: str = RUN_KEY) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


# ---------------------------------------------------------------- zasobnik systemowy
class Tray:
    """Ikona przy zegarze. Zdarzenia trafiają do on_event(nazwa) - wywoływane z wątku zasobnika!"""

    def __init__(self, image, on_event: Callable[[str], None], widget_on: Callable[[], bool]) -> None:
        import pystray

        item = pystray.MenuItem
        menu = pystray.Menu(
            item("Pokaż okno", lambda: on_event("show"), default=True),
            item("Widget na pulpicie", lambda: on_event("toggle_widget"), checked=lambda _i: widget_on()),
            item("Włącz / wyłącz światła", lambda: on_event("power")),
            pystray.Menu.SEPARATOR,
            item("Zakończ", lambda: on_event("quit")),
        )
        self.icon = pystray.Icon(APP_NAME, image, "ELK LED", menu)
        self.icon.run_detached()

    def notify(self, text: str) -> None:
        try:
            self.icon.notify(text, "ELK LED")
        except Exception:
            pass

    def refresh(self) -> None:
        try:
            self.icon.update_menu()
        except Exception:
            pass

    def stop(self) -> None:
        try:
            self.icon.stop()
        except Exception:
            pass
