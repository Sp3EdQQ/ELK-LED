"""Wspólny wygląd: kolory interfejsu, paleta świateł i ikony (Segoe Fluent Icons)."""
from __future__ import annotations

import customtkinter as ctk

# (jasny motyw, ciemny motyw)
BG = ("#f2f2f2", "#121212")
SIDEBAR = ("#e8e8e8", "#181818")
CARD = ("#ffffff", "#1e1e1e")
CARD2 = ("#e9e9e9", "#2a2a2a")
CARD2_HOVER = ("#dcdcdc", "#363636")
SELECTED = ("#d0d0d0", "#404040")  # wybrana zakładka i opcja
SELECTED_HOVER = ("#c4c4c4", "#4a4a4a")
TEXT = ("#1a1a1a", "#f2f2f2")
DIM = ("#6a6a6a", "#a0a0a0")
# UI jest szare, żeby jedynym kolorem w oknie był kolor świateł
ACCENT = ("#262626", "#ebebeb")
ACCENT_HOVER = ("#404040", "#d2d2d2")
ON_ACCENT = ("#ffffff", "#161616")  # tekst i ikony na ACCENT
SWITCH_ON = ("#8c8c8c", "#8c8c8c")
SWITCH_KNOB = ("#262626", "#ffffff")
GREEN, AMBER, GREY, RED = "#2fbf71", "#f0a43a", "#7d7d7d", "#e5484d"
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


def apply_defaults() -> None:
    """Domyślne kolory customtkinter są niebieskie i zakładają biały tekst na akcencie."""
    theme = ctk.ThemeManager.theme
    theme["CTkButton"].update(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT)
    theme["CTkCheckBox"].update(checkmark_color=ON_ACCENT, border_color=("#8a8a8a", "#7a7a7a"))
    theme["CTkSwitch"].update(fg_color=("#cfcfcf", "#454545"), progress_color=SWITCH_ON,
                              button_color=SWITCH_KNOB, button_hover_color=SWITCH_KNOB)


def resolve(color: tuple[str, str] | str) -> str:
    if isinstance(color, str):
        return color
    return color[1] if ctk.get_appearance_mode() == "Dark" else color[0]


def mix(a, b, t: float) -> tuple[int, int, int]:
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))  # type: ignore[return-value]


def to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in rgb)
