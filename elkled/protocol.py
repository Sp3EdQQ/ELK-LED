"""Protokół BLE sterowników taśm LED ELK-BLEDOM (aplikacje "ELK", "duoCo", "Lotus Lantern").

Każda komenda to 9-bajtowa ramka 0x7E ... 0xEF wysyłana do charakterystyki 0xFFF3
jako "write without response". Bajty pochodzą z integracji Home Assistant
dave-code-ruiz/elkbledom (models.json / elkbledom.py) - różne partie sterowników
mają nieco inne ramki, dlatego są tu warianty.
"""
from __future__ import annotations

import colorsys
import math
from dataclasses import dataclass
from datetime import datetime

SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
WRITE_UUIDS = (
    "0000fff3-0000-1000-8000-00805f9b34fb",
    "0000ffe1-0000-1000-8000-00805f9b34fb",
)

# Prefiksy nazw, po których skaner rozpoznaje "nasze" sterowniki.
KNOWN_NAME_PREFIXES = ("ELK-", "ELK_", "MELK", "LEDBLE", "BLEDOM", "DUOCO", "LED-", "ELK BLEDOM")


def is_known_name(name: str | None) -> bool:
    return bool(name) and name.upper().startswith(KNOWN_NAME_PREFIXES)


@dataclass(frozen=True)
class Variant:
    key: str
    label: str
    on: tuple
    off: tuple
    color: tuple       # "r", "g", "b" -> 0..255
    brightness: tuple  # "v" -> 0..100


VARIANTS: dict[str, Variant] = {
    v.key: v
    for v in (
        Variant(
            "standard", "ELK-BLEDOM (standard)",
            on=(0x7E, 0x00, 0x04, 0xF0, 0x00, 0x01, 0xFF, 0x00, 0xEF),
            off=(0x7E, 0x00, 0x04, 0x00, 0x00, 0x00, 0xFF, 0x00, 0xEF),
            color=(0x7E, 0x00, 0x05, 0x03, "r", "g", "b", 0x00, 0xEF),
            brightness=(0x7E, 0x00, 0x01, "v", 0xFF, 0x00, 0xFF, 0x00, 0xEF),
        ),
        Variant(
            "h13", "ELK-BLEDOM (nowsza partia)",
            on=(0x7E, 0x04, 0x04, 0xF0, 0x00, 0x01, 0xFF, 0x00, 0xEF),
            off=(0x7E, 0x04, 0x04, 0x00, 0x00, 0x00, 0xFF, 0x00, 0xEF),
            color=(0x7E, 0x07, 0x05, 0x03, "r", "g", "b", 0x10, 0xEF),
            brightness=(0x7E, 0x04, 0x01, "v", 0x01, 0xFF, 0x02, 0x01, 0xEF),
        ),
        Variant(
            "bledob", "ELK-BLEDOB / ELK-BLEDOM0E",
            on=(0x7E, 0x07, 0x04, 0xFF, 0x00, 0x01, 0x02, 0x01, 0xEF),
            off=(0x7E, 0x07, 0x04, 0x00, 0x00, 0x00, 0x02, 0x01, 0xEF),
            color=(0x7E, 0x07, 0x05, 0x03, "r", "g", "b", 0x0A, 0xEF),
            brightness=(0x7E, 0x04, 0x01, "v", 0x01, 0xFF, 0x02, 0x01, 0xEF),
        ),
        Variant(
            "bleddm", "ELK-BLEDDM",
            on=(0x7E, 0x04, 0x04, 0xF0, 0x00, 0x01, 0xFF, 0x00, 0xEF),
            off=(0x7E, 0x04, 0x04, 0x00, 0x00, 0x00, 0xFF, 0x00, 0xEF),
            color=(0x7E, 0x00, 0x05, 0x03, "r", "g", "b", 0x00, 0xEF),
            brightness=(0x7E, 0x04, 0x01, "v", 0xFF, 0x00, 0xFF, 0x00, 0xEF),
        ),
    )
}


def detect_variant(name: str | None, write_handle: int | None) -> str:
    """Wybiera wariant ramek na podstawie nazwy i uchwytu charakterystyki zapisu."""
    n = (name or "").upper()
    if n.startswith(("ELK-BLEDOB", "ELK-BLEDOM0E")):
        return "bledob"
    if n.startswith("ELK-BLEDDM"):
        return "bleddm"
    if write_handle == 13:
        return "h13"
    return "standard"


def _fill(template: tuple, **vals: int) -> bytes:
    return bytes(max(0, min(255, int(vals[x]))) if isinstance(x, str) else x for x in template)


def cmd_power(variant: Variant, on: bool) -> bytes:
    return bytes(variant.on if on else variant.off)


def cmd_color(variant: Variant, r: int, g: int, b: int) -> bytes:
    return _fill(variant.color, r=r, g=g, b=b)


def cmd_brightness(variant: Variant, percent: int) -> bytes:
    return _fill(variant.brightness, v=max(0, min(100, percent)))


def cmd_sync_time(now: datetime | None = None) -> bytes:
    now = now or datetime.now()
    return bytes((0x7E, 0x00, 0x83, now.hour, now.minute, now.second, now.isoweekday(), 0x00, 0xEF))


# Harmonogram w sterowniku: bit0 = poniedziałek ... bit6 = niedziela, bit7 = aktywny.
WEEKDAY_BITS = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40)
WEEKDAY_NAMES = ("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd")


def cmd_schedule(turn_on: bool, hour: int, minute: int, days_mask: int, enabled: bool) -> bytes:
    value = (days_mask & 0x7F) | (0x80 if enabled else 0x00)
    return bytes((0x7E, 0x00, 0x82, hour % 24, minute % 60, 0x00, 0x00 if turn_on else 0x01, value, 0xEF))


# --- pomocnicze konwersje kolorów -------------------------------------------------

def hex_to_rgb(text: str) -> tuple[int, int, int] | None:
    t = text.strip().lstrip("#")
    if len(t) == 3:
        t = "".join(c * 2 for c in t)
    if len(t) != 6:
        return None
    try:
        return int(t[0:2], 16), int(t[2:4], 16), int(t[4:6], 16)
    except ValueError:
        return None


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in rgb)


def hsv_to_rgb255(h: float, s: float, v: float = 1.0) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return round(r * 255), round(g * 255), round(b * 255)


def kelvin_to_rgb(kelvin: float) -> tuple[int, int, int]:
    """Przybliżenie barwy ciała doskonale czarnego (T. Helland) - biel na taśmie RGB."""
    t = max(1000.0, min(40000.0, kelvin)) / 100.0
    if t <= 66:
        r = 255.0
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * ((t - 60) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60) ** -0.0755148492)
        b = 255.0
    return tuple(int(max(0, min(255, c))) for c in (r, g, b))  # type: ignore[return-value]
