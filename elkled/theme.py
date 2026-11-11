"""Wspólny wygląd: kolory interfejsu, paleta świateł i ikony (Segoe Fluent Icons)."""
from __future__ import annotations

import customtkinter as ctk

# (jasny motyw, ciemny motyw)
BG = ("#eef0f5", "#0f0f15")
SIDEBAR = ("#e3e6ee", "#16161e")
CARD = ("#ffffff", "#1c1c26")
CARD2 = ("#eef0f5", "#262633")
CARD2_HOVER = ("#e0e3eb", "#30303f")
TEXT = ("#16161d", "#f0f0f5")
DIM = ("#6b6e7d", "#9a9cad")
ACCENT = ("#6d4aff", "#7c5cff")
ACCENT_HOVER = ("#5a37f0", "#6a4af0")
GREEN, AMBER, GREY, RED = "#2fbf71", "#f0a43a", "#7a7d8a", "#e5484d"
RED_HOVER = "#c93a3f"
WHITE = "#ffffff"

PALETTE = (
    ("Czerwony", (255, 0, 0)), ("Pomarańczowy", (255, 80, 0)), ("Żółty", (255, 200, 0)),
    ("Limonkowy", (140, 255, 0)), ("Zielony", (0, 255, 40)), ("Morski", (0, 255, 170)),
    ("Błękitny", (0, 190, 255)), ("Niebieski", (0, 50, 255)), ("Indygo", (80, 0, 255)),
    ("Fioletowy", (170, 0, 255)), ("Różowy", (255, 0, 190)), ("Malinowy", (255, 0, 80)),
)
WHITES = (("Ciepła", 2700), ("Neutralna", 4000), ("Dzienna", 5000), ("Zimna", 6500))
KELVIN_MIN, KELVIN_MAX = 2700, 6500

# glify
G_POWER, G_BULB, G_BT, G_STAR = "", "", "", ""
G_CLOSE, G_OPEN, G_SUN, G_PIN = "", "", "", ""


def resolve(color: tuple[str, str] | str) -> str:
    if isinstance(color, str):
        return color
    return color[1] if ctk.get_appearance_mode() == "Dark" else color[0]


def mix(a, b, t: float) -> tuple[int, int, int]:
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))  # type: ignore[return-value]


def to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in rgb)
