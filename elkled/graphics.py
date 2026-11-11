"""Grafika rysowana w kodzie: ikony, koło kolorów, podglądy efektów i ikona aplikacji."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .protocol import hex_to_rgb

_ICON_FONT: str | None | bool = False


def icon_font_path() -> str | None:
    """Systemowa czcionka ikon: Segoe Fluent Icons (Windows 11) lub Segoe MDL2 Assets (Windows 10)."""
    global _ICON_FONT
    if _ICON_FONT is False:
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        _ICON_FONT = next((str(fonts / n) for n in ("SegoeIcons.ttf", "segmdl2.ttf") if (fonts / n).exists()), None)
    return _ICON_FONT  # type: ignore[return-value]


@lru_cache(maxsize=4)
def _icon_font(size: int):
    path = icon_font_path()
    if not path:
        return None
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return None


@lru_cache(maxsize=128)
def icon_image(glyph: str, color: str, px: int = 64) -> Image.Image | None:
    """Ikona z czcionki systemowej jako obrazek RGBA (None, gdy czcionki brak). Wynik jest zapamiętywany."""
    font = _icon_font(int(px * 0.78))
    if font is None:
        return None
    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    left, top, right, bottom = draw.textbbox((0, 0), glyph, font=font)
    if right - left < 2 or bottom - top < 2:
        return None
    draw.text(((px - (right - left)) / 2 - left, (px - (bottom - top)) / 2 - top), glyph, font=font, fill=color)
    return img


def hsv_to_rgb_array(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Wektorowa konwersja HSV (0..1) -> RGB (0..1), wynik ma kształt (..., 3)."""
    h6 = (h % 1.0) * 6.0
    i = np.floor(h6).astype(int) % 6
    f = h6 - np.floor(h6)
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    choices = [
        np.stack((v, t, p), -1), np.stack((q, v, p), -1), np.stack((p, v, t), -1),
        np.stack((p, q, v), -1), np.stack((t, p, v), -1), np.stack((v, p, q), -1),
    ]
    return np.select([i[..., None] == k for k in range(6)], choices)


def _polar(n: int):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    c = (n - 1) / 2.0
    dx, dy = x - c, y - c
    r = np.sqrt(dx * dx + dy * dy) / (n / 2.0)
    hue = (np.arctan2(-dy, dx) / (2 * np.pi)) % 1.0
    return r, hue


def make_wheel(diameter: int, bg_hex: str) -> Image.Image:
    """Koło barw: kąt = odcień, promień = nasycenie; krawędź wygładzona na tle bg_hex."""
    r, hue = _polar(diameter)
    sat = np.clip(r, 0, 1)
    rgb = hsv_to_rgb_array(hue, sat, np.ones_like(sat))
    alpha = np.clip((1.0 - r) * diameter / 2.0 + 0.5, 0, 1)[..., None]
    bg = np.array(hex_to_rgb(bg_hex) or (0, 0, 0), dtype=np.float32) / 255.0
    out = rgb * alpha + bg * (1 - alpha)
    return Image.fromarray((out * 255).astype(np.uint8), "RGB")


def dot_image(color: str, px: int = 32) -> Image.Image:
    """Kółko statusu (online / łączenie / offline) do przycisków świateł."""
    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((px * 0.12, px * 0.12, px * 0.88, px * 0.88), fill=color)
    return img


def make_icon(size: int = 256) -> Image.Image:
    r, hue = _polar(size)
    rgb = hsv_to_rgb_array(hue, np.ones_like(r), np.ones_like(r))
    aa = 1.5 / (size / 2.0)
    ring = np.clip((0.98 - r) / aa, 0, 1) * np.clip((r - 0.58) / aa, 0, 1)
    glow = np.clip(1.0 - r / 0.46, 0, 1) ** 0.6
    disc = np.clip((0.98 - r) / aa, 0, 1)
    base = np.array([0.09, 0.09, 0.12])
    col = base * (1 - ring[..., None]) + rgb * ring[..., None]
    col = col * (1 - glow[..., None]) + np.array([1.0, 0.97, 0.9]) * glow[..., None]
    out = np.dstack([np.clip(col, 0, 1) * 255, disc * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def ensure_icon_file(path: Path) -> Path | None:
    try:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            make_icon(256).save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        return path
    except OSError:
        return None
