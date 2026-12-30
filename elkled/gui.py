"""Główne okno aplikacji ELK LED (customtkinter): jeden kolor dla wszystkich świateł."""
from __future__ import annotations

import colorsys
import math
import queue
import sys
import threading
import time
import tkinter as tk
import uuid
from datetime import datetime

import customtkinter as ctk
from PIL import ImageTk

from . import config
from . import protocol as P
from . import system
from .ble import LedController
from .phone import MAX_LENGTH, transfer_code
from .graphics import dot_image, ensure_icon_file, icon_image, make_icon, make_wheel
from .tuya import BulbHub, TuyaLogin
from .widget import DesktopWidget

from .theme import (ACCENT, ACCENT_HOVER, AMBER, BG, CARD, CARD2, CARD2_HOVER, DIM, G_BT, G_BULB, G_PIN,
                    G_POWER, G_STAR, GREEN, GREY, KELVIN_MAX, KELVIN_MIN, ON_ACCENT, PALETTE, RED, RED_HOVER,
                    SELECTED, SELECTED_HOVER, SIDEBAR, SWITCH_ON, TEXT, WHITE, WHITES, apply_defaults, resolve)
from .theme import mix as _mix
from .theme import to_hex as _hex

THEMES = {"Ciemny": "dark", "Jasny": "light", "Systemowy": "system"}
PAGES = (
    ("Kolor", "", "Jeden kolor dla wszystkich zaznaczonych świateł"),
    ("Urządzenia", "", "Taśma LED i żarówki Wi-Fi"),
    ("Timer", "", "Wyłącznik czasowy i harmonogram taśmy"),
    ("Ustawienia", "", "Połączenie, wygląd i dziennik"),
)
SLEEP_CHOICES = ("15 min", "30 min", "60 min", "90 min", "120 min")


def _qr_image(data: str, border: int = 2):
    import qrcode

    # najniższa korekcja błędów: rzadszy kod łatwiej odczytać z ekranu
    qr = qrcode.QRCode(border=border, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_L)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    pil = img.get_image() if hasattr(img, "get_image") else img._img
    return pil.convert("RGB")


# ================================================================ widżety rysowane
class ColorWheel(tk.Canvas):
    """Koło barw: kliknięcie / przeciąganie wybiera odcień i nasycenie."""

    def __init__(self, master, diameter: int, command, on_release=None) -> None:
        self.pad = max(10, diameter // 20)
        self.d = diameter
        size = diameter + 2 * self.pad
        super().__init__(master, width=size, height=size, highlightthickness=0, bd=0, cursor="crosshair")
        self.command = command
        self.on_release = on_release
        self.h, self.s = 0.0, 0.0
        self._photo = None
        self._img = self.create_image(self.pad, self.pad, anchor="nw")
        self._outer = self.create_oval(0, 0, 0, 0, outline="#000000", width=1)
        self._ring = self.create_oval(0, 0, 0, 0, outline="#ffffff", width=3)
        self._dot = self.create_oval(0, 0, 0, 0, outline="", fill="#ffffff")
        self.bind("<Button-1>", self._mouse)
        self.bind("<B1-Motion>", self._mouse)
        self.bind("<ButtonRelease-1>", lambda e: self.on_release and self.on_release())

    def render(self, bg_hex: str) -> None:
        self.configure(bg=bg_hex)
        self._photo = ImageTk.PhotoImage(make_wheel(self.d, bg_hex), master=self)
        self.itemconfigure(self._img, image=self._photo)
        self._place_marker()

    def set_hs(self, h: float, s: float) -> None:
        self.h, self.s = h % 1.0, max(0.0, min(1.0, s))
        self._place_marker()

    def _place_marker(self) -> None:
        c = self.pad + self.d / 2
        radius = self.d / 2
        a = self.h * 2 * math.pi
        x = c + math.cos(a) * self.s * radius
        y = c - math.sin(a) * self.s * radius
        m = max(9, self.d // 24)
        self.coords(self._outer, x - m - 2, y - m - 2, x + m + 2, y + m + 2)
        self.coords(self._ring, x - m, y - m, x + m, y + m)
        self.coords(self._dot, x - m + 3, y - m + 3, x + m - 3, y + m - 3)
        self.itemconfigure(self._dot, fill=P.rgb_to_hex(P.hsv_to_rgb255(self.h, self.s)))

    def _mouse(self, e) -> None:
        c = self.pad + self.d / 2
        dx, dy = e.x - c, e.y - c
        s = min(1.0, math.hypot(dx, dy) / (self.d / 2))
        h = (math.atan2(-dy, dx) / (2 * math.pi)) % 1.0
        self.set_hs(h, s)
        self.command(h, s)


class GlowStrip(tk.Canvas):
    """Podgląd świecącej taśmy LED. Same kształty canvas - zmiana koloru kosztuje prawie nic."""

    LAYERS = 20
    DOTS = 16

    def __init__(self, master, width: int, height: int, scale: float) -> None:
        w, h = int(width * scale), int(height * scale)
        super().__init__(master, width=w, height=h, highlightthickness=0, bd=0)
        self._last = None
        bar_h = h * 0.2
        x0, x1, cy = w * 0.08, w * 0.92, h / 2
        self._glow = []
        for i in range(self.LAYERS):  # od zewnętrznej (najsłabszej) do wewnętrznej
            spread = 1.0 - i / self.LAYERS
            pad = bar_h * (0.15 + 1.75 * spread)
            self._glow.append(self._capsule(x0 - pad * 0.45, cy - bar_h / 2 - pad, x1 + pad * 0.45,
                                            cy + bar_h / 2 + pad))
        self._bar = self._capsule(x0, cy - bar_h / 2, x1, cy + bar_h / 2)
        r = bar_h * 0.2
        step = (x1 - x0 - bar_h) / self.DOTS
        self._dots = [self.create_oval(x0 + bar_h / 2 + step * (k + 0.5) - r, cy - r,
                                       x0 + bar_h / 2 + step * (k + 0.5) + r, cy + r, outline="", width=0)
                      for k in range(self.DOTS)]

    def _capsule(self, x0, y0, x1, y1) -> list[int]:
        d = y1 - y0
        return [self.create_oval(x0, y0, x0 + d, y1, outline="", width=0),
                self.create_oval(x1 - d, y0, x1, y1, outline="", width=0),
                self.create_rectangle(x0 + d / 2, y0, x1 - d / 2, y1, outline="", width=0)]

    def show(self, rgb, intensity: float, bg_hex: str) -> None:
        key = (tuple(rgb), round(intensity, 3), bg_hex)
        if key == self._last:
            return
        self._last = key
        self.configure(bg=bg_hex)
        bg = P.hex_to_rgb(bg_hex) or (0, 0, 0)
        on = intensity > 0.01 and max(rgb) > 0
        for i, items in enumerate(self._glow):
            t = (i + 1) / self.LAYERS
            a = (t ** 2.2) * 0.8 * min(1.0, 0.3 + intensity) if on else 0.0
            col = _hex(_mix(bg, rgb, a))
            for item in items:
                self.itemconfigure(item, fill=col)
        grey = (128, 128, 128)
        bar = _mix(bg, rgb, 0.35 + 0.65 * intensity) if on else _mix(bg, grey, 0.35)
        dot = _mix(bar, (255, 255, 255), 0.55) if on else _mix(bg, grey, 0.55)
        for item in self._bar:
            self.itemconfigure(item, fill=_hex(bar))
        for item in self._dots:
            self.itemconfigure(item, fill=_hex(dot))


# ================================================================ okno główne
class App(ctk.CTk):
    def __init__(self, start_hidden: bool = False) -> None:
        self.cfg = config.load()
        ctk.set_appearance_mode(THEMES.get(self.cfg["theme"], "dark"))
        ctk.set_default_color_theme("blue")
        apply_defaults()
        super().__init__(fg_color=BG)
        self.title("ELK LED")
        self.geometry("1100x820")
        self.minsize(1040, 740)

        ico = ensure_icon_file(config.APP_DIR / "elkled.ico")
        self._ico = str(ico) if ico else None
        if self._ico:
            try:
                self.iconbitmap(self._ico)
            except tk.TclError:
                self._ico = None
        try:
            self.scale = ctk.ScalingTracker.get_widget_scaling(self)
        except Exception:
            self.scale = 1.0

        self.f_page = ctk.CTkFont("Segoe UI", 24, "bold")
        self.f_title = ctk.CTkFont("Segoe UI", 18, "bold")
        self.f_head = ctk.CTkFont("Segoe UI", 15, "bold")
        self.f_nav = ctk.CTkFont("Segoe UI", 14)
        self.f_norm = ctk.CTkFont("Segoe UI", 13)
        self.f_small = ctk.CTkFont("Segoe UI", 11)
        self.f_tile = ctk.CTkFont("Segoe UI", 12, "bold")
        self._dots = {c: ctk.CTkImage(dot_image(c), size=(10, 10)) for c in (GREEN, AMBER, GREY)}

        self.ctrl = LedController()
        self.ctrl.variant_override = self.cfg["variant"]
        self.hub = BulbHub()
        self.ui_events: queue.Queue = queue.Queue()

        self.conn_state = "disconnected"
        self.color: tuple[int, int, int] = tuple(self.cfg["color"])  # type: ignore[assignment]
        self.white_k: int | None = None  # None = kolor, liczba = biel o tej temperaturze
        self.power_on = True
        self.strip_on = True
        self.sleep_deadline: float | None = None
        self._sleep_fired = False
        self.scan_window: ctk.CTkToplevel | None = None
        self.scan_results: list[dict] = []
        self.scanning = False
        self.dev_rows: dict[str, dict] = {}
        self.chips: dict[str, ctk.CTkButton] = {}
        self.group_chips: dict[str, ctk.CTkButton] = {}
        self.chip_all: ctk.CTkButton | None = None
        self.group_win: ctk.CTkToplevel | None = None
        self.widget: DesktopWidget | None = None
        self.tray: system.Tray | None = None
        self.app_events: queue.Queue = queue.Queue()  # zasobnik / druga kopia programu
        self._closing = False
        self._chip_state: dict = {}
        self.tiles: dict[str, ctk.CTkButton] = {}
        self.sel_tile: str | None = None
        self.btn_connect: ctk.CTkButton | None = None
        self.login_win: ctk.CTkToplevel | None = None
        self.phone_win: ctk.CTkToplevel | None = None
        self.login: TuyaLogin | None = None
        self.current_page: str | None = None
        self._save_job = None
        self._wheel_mode = None
        self._toast_job = None
        self._sb_cache: dict = {}

        self._build_sidebar()
        self._build_main()
        self._update_color_ui(self.color)
        self._select_tile(next((n for n, rgb in PALETTE if rgb == self.color), None))
        self._update_power_ui()
        self.hub.set_bulbs(self.cfg["bulbs"])
        self._set_state_ui("disconnected", "")
        self._show_page(self.cfg["tab"])
        self.after(30, self._render_theme)

        if start_hidden:  # autostart: sam widget, główne okno schowane
            self.withdraw()
        self._start_tray()
        system.listen_for_show_requests(lambda: self.app_events.put("show"))
        if self.cfg["widget"] or start_hidden:
            self.after(300, self.show_widget)

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(50, self._poll)
        self.after(1000, self._tick)

        if self.cfg["address"]:
            if self.cfg["auto_connect"]:
                self.ctrl.connect(self.cfg["address"], self.cfg["name"])
        elif not start_hidden:
            self.after(400, self.open_scanner)

    # ================================================================ elementy wspólne
    def _glyph(self, glyph: str, color, size: int = 20) -> ctk.CTkImage | None:
        light_c, dark_c = (color, color) if isinstance(color, str) else color
        light, dark = icon_image(glyph, light_c), icon_image(glyph, dark_c)
        if light is None or dark is None:
            return None
        return ctk.CTkImage(light_image=light, dark_image=dark, size=(size, size))

    def _card(self, master) -> ctk.CTkFrame:
        return ctk.CTkFrame(master, fg_color=CARD, corner_radius=18)

    def _title(self, master, text: str, hint: str | None = None, pady=(18, 2)) -> None:
        ctk.CTkLabel(master, text=text, font=self.f_head, text_color=TEXT, anchor="w").pack(fill="x", padx=20, pady=pady)
        if hint:
            self._autowrap(ctk.CTkLabel(master, text=hint, font=self.f_small, text_color=DIM, anchor="w",
                                        justify="left")).pack(fill="x", padx=20, pady=(0, 4))

    def _autowrap(self, label: ctk.CTkLabel, padx: int = 20) -> ctk.CTkLabel:
        """Zawija tekst do szerokości kontenera etykiety (minus marginesy).

        Szerokość bierzemy z rodzica, a nie z samej etykiety - inaczej zmiana zawijania zmieniałaby
        rozmiar etykiety i wpadalibyśmy w pętlę przeliczeń.
        """
        master = label.master
        state: dict = {"job": None, "width": None}

        def apply() -> None:
            state["job"] = None
            try:
                width = int(master.winfo_width() / self.scale) - 2 * padx - 4
            except tk.TclError:
                return
            if width >= 60 and (state["width"] is None or abs(state["width"] - width) > 2):
                state["width"] = width
                label.configure(wraplength=width)

        def on_resize(_event=None) -> None:
            if state["job"] is None:
                state["job"] = label.after_idle(apply)

        master.bind("<Configure>", on_resize, add="+")
        label.after(50, on_resize)
        return label

    def _segmented(self, master, values, command) -> ctk.CTkSegmentedButton:
        return ctk.CTkSegmentedButton(master, values=list(values), command=command, height=34,
                                      selected_color=SELECTED, selected_hover_color=SELECTED_HOVER,
                                      unselected_color=CARD2, unselected_hover_color=CARD2_HOVER,
                                      fg_color=CARD2, text_color=TEXT, font=self.f_norm)

    def _slider_row(self, master, title: str, from_: int, to: int, value: int, command,
                    fmt=lambda v: f"{v}%", padx: int = 20, pady=(10, 0), steps: int | None = None):
        head = ctk.CTkFrame(master, fg_color="transparent")
        head.pack(fill="x", padx=padx, pady=pady)
        ctk.CTkLabel(head, text=title, font=self.f_norm, text_color=TEXT, height=20).pack(side="left")
        val = ctk.CTkLabel(head, text=fmt(value), font=self.f_norm, text_color=DIM, height=20)
        val.pack(side="right")

        def on_change(v: float) -> None:
            iv = int(round(v))
            val.configure(text=fmt(iv))
            command(iv)

        slider = ctk.CTkSlider(master, from_=from_, to=to, number_of_steps=steps or (to - from_), command=on_change,
                               height=18, progress_color=ACCENT, button_color=ACCENT,
                               button_hover_color=ACCENT_HOVER, fg_color=CARD2)
        slider.set(value)
        slider.pack(fill="x", padx=padx, pady=(4, 4))
        slider.value_label = val  # type: ignore[attr-defined]
        slider.fmt = fmt  # type: ignore[attr-defined]
        return slider

    @staticmethod
    def _set_slider(slider: ctk.CTkSlider, value: int) -> None:
        slider.set(value)
        slider.value_label.configure(text=slider.fmt(value))  # type: ignore[attr-defined]

    # ================================================================ pasek boczny
    def _build_sidebar(self) -> None:
        sb = ctk.CTkFrame(self, fg_color=SIDEBAR, corner_radius=0, width=232)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)

        logo = ctk.CTkFrame(sb, fg_color="transparent")
        logo.pack(fill="x", padx=20, pady=(24, 26))
        self._logo = ctk.CTkImage(make_icon(128), size=(40, 40))
        ctk.CTkLabel(logo, text="", image=self._logo).pack(side="left")
        names = ctk.CTkFrame(logo, fg_color="transparent")
        names.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(names, text="ELK LED", font=self.f_title, text_color=TEXT, anchor="w", height=24).pack(fill="x")
        ctk.CTkLabel(names, text="sterowanie światłem", font=self.f_small, text_color=DIM, anchor="w",
                     height=14).pack(fill="x")

        self.nav: dict[str, tuple] = {}
        for name, glyph, _ in PAGES:
            normal, active = self._glyph(glyph, DIM, 20), self._glyph(glyph, TEXT, 20)
            btn = ctk.CTkButton(sb, text=("   " + name) if normal else name, image=normal, compound="left",
                                anchor="w", height=46, corner_radius=12, fg_color="transparent",
                                hover_color=CARD2_HOVER, text_color=TEXT, font=self.f_nav,
                                command=lambda n=name: self._show_page(n))
            btn.pack(fill="x", padx=14, pady=3)
            self.nav[name] = (btn, normal, active)

        box = ctk.CTkFrame(sb, fg_color=CARD, corner_radius=14)
        box.pack(side="bottom", fill="x", padx=14, pady=(8, 16))
        pin = self._glyph(G_PIN, TEXT, 16)
        self.btn_widget = ctk.CTkButton(sb, text=" Ukryj widget" if self.cfg["widget"] else " Widget na pulpicie",
                                        image=pin, compound="left", height=40, corner_radius=12, font=self.f_norm,
                                        fg_color=CARD, hover_color=CARD2_HOVER, text_color=TEXT,
                                        command=self.toggle_widget)
        self.btn_widget.pack(side="bottom", fill="x", padx=14)
        self.sb_rows: dict[str, tuple] = {}
        for i, (key, title) in enumerate((("strip", "Taśma"), ("bulbs", "Żarówki"))):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=(12 if i == 0 else 2, 12 if i == 1 else 2))
            dot = ctk.CTkLabel(row, text="●", font=ctk.CTkFont("Segoe UI", 12), text_color=GREY, width=10, height=18)
            dot.pack(side="left")
            ctk.CTkLabel(row, text=title, font=self.f_small, text_color=TEXT, height=18).pack(side="left", padx=(6, 0))
            val = ctk.CTkLabel(row, text="", font=self.f_small, text_color=DIM, height=18)
            val.pack(side="right")
            self.sb_rows[key] = (dot, val)

    def _show_page(self, name: str) -> None:
        if name not in self.pages:
            name = "Kolor"
        if self.current_page == name:
            return
        if self.current_page:
            self.pages[self.current_page].pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.current_page = name
        for n, (btn, normal, active) in self.nav.items():
            sel = n == name
            btn.configure(fg_color=SELECTED if sel else "transparent",
                          hover_color=SELECTED_HOVER if sel else CARD2_HOVER, image=active if sel else normal)
        self.lbl_page_title.configure(text=name)
        self.lbl_page_sub.configure(text=next(s for n, _, s in PAGES if n == name))
        if self.cfg["tab"] != name:
            self.cfg["tab"] = name
            self._schedule_save()

    # ================================================================ część główna
    def _build_main(self) -> None:
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(side="left", fill="both", expand=True, padx=24, pady=(20, 22))
        self._build_topbar(main)
        self._build_hero(main)
        host = ctk.CTkFrame(main, fg_color="transparent")
        host.pack(fill="both", expand=True, pady=(16, 0))
        builders = {"Kolor": self._build_color_page, "Urządzenia": self._build_devices_page,
                    "Timer": self._build_timer_page, "Ustawienia": self._build_settings_page}
        self.pages: dict[str, ctk.CTkFrame] = {}
        for name, _, _ in PAGES:
            page = ctk.CTkFrame(host, fg_color="transparent")
            self.pages[name] = page
            builders[name](page)

    def _build_topbar(self, master) -> None:
        bar = ctk.CTkFrame(master, fg_color="transparent")
        bar.pack(fill="x")
        titles = ctk.CTkFrame(bar, fg_color="transparent")
        titles.pack(side="left", fill="x", expand=True)
        self.lbl_page_title = ctk.CTkLabel(titles, text="", font=self.f_page, text_color=TEXT, anchor="w", height=32)
        self.lbl_page_title.pack(fill="x")
        self.lbl_page_sub = ctk.CTkLabel(titles, text="", font=self.f_norm, text_color=DIM, anchor="w", height=18)
        self.lbl_page_sub.pack(fill="x")
        # krótkie komunikaty (np. brak połączenia) - znikają same
        self.lbl_toast = ctk.CTkLabel(bar, text="", font=self.f_norm, text_color=WHITE, fg_color="transparent",
                                      corner_radius=12, height=36)
        self.lbl_toast.pack(side="right")

    def _build_hero(self, master) -> None:
        hero = self._card(master)
        hero.pack(fill="x", pady=(16, 0))
        hero.grid_columnconfigure(1, weight=1)
        self._img_power_on = self._glyph(G_POWER, ON_ACCENT, 26)
        self._img_power_off = self._glyph(G_POWER, DIM, 26)
        self.btn_power = ctk.CTkButton(hero, text="" if self._img_power_on else "⏻", image=self._img_power_on,
                                       width=66, height=66, corner_radius=20, font=ctk.CTkFont("Segoe UI", 22),
                                       command=self._toggle_power)
        self.btn_power.grid(row=0, column=0, padx=(20, 18), pady=(20, 10))
        box = ctk.CTkFrame(hero, fg_color="transparent")
        box.grid(row=0, column=1, sticky="ew", pady=(18, 6))
        self.sl_bright = self._slider_row(box, "Jasność", 0, 100, int(self.cfg["brightness"]), self._on_brightness,
                                          padx=0, pady=(0, 0))
        self.glow = GlowStrip(hero, 320, 70, self.scale)
        self.glow.grid(row=0, column=2, padx=(22, 22), pady=(10, 0))
        self.groups_row = ctk.CTkFrame(hero, fg_color="transparent")
        self.groups_row.grid(row=1, column=0, columnspan=3, sticky="ew", padx=20, pady=(4, 0))
        self.chips_row = ctk.CTkFrame(hero, fg_color="transparent")
        self.chips_row.grid(row=2, column=0, columnspan=3, sticky="ew", padx=20, pady=(8, 18))
        self._render_chips()

    # ---------------------------------------------------------------- przyciski świateł
    def _lights(self) -> list[tuple[str, str]]:
        return [("strip", "Taśma LED")] + [(b["id"], b["name"]) for b in self.cfg["bulbs"]]

    def _light_status(self, key: str) -> tuple[str, str]:
        if key == "strip":
            st = self.conn_state
            if st == "connected":
                return GREEN, "połączona"
            if st in ("connecting", "reconnecting"):
                return AMBER, "łączenie…"
            return GREY, "nie połączona" if self.cfg["address"] else "nie dodana"
        bulb = self.hub.bulbs.get(key)
        if bulb is None:
            return GREY, ""
        if bulb.online:
            return GREEN, "włączona" if bulb.is_on else "wyłączona" if bulb.is_on is False else "w sieci"
        if not bulb.ip:
            return AMBER, "szukam w sieci…"
        if not bulb.attempted:
            return AMBER, "łączenie…"
        return GREY, "brak połączenia"

    def _chip(self, master, text: str, command, image=None) -> ctk.CTkButton:
        b = ctk.CTkButton(master, text=text, image=image, compound="left", width=40, height=32, corner_radius=16,
                          font=self.f_norm, command=command)
        b.pack(side="left", padx=(0, 6))
        return b

    def _link_chip(self, master, text: str, command) -> None:
        ctk.CTkButton(master, text=text, width=40, height=32, corner_radius=16, font=self.f_norm,
                      fg_color="transparent", hover_color=CARD2_HOVER, text_color=ACCENT,
                      command=command).pack(side="left")

    def _render_chips(self) -> None:
        """Dwa rzędy przycisków w panelu górnym: grupy (z "Wszystkie") i pojedyncze światła."""
        for row in (self.groups_row, self.chips_row):
            for w in row.winfo_children():
                w.destroy()
        self.chips, self.group_chips, self._chip_state = {}, {}, {}

        ctk.CTkLabel(self.groups_row, text="Grupy:", font=self.f_norm, text_color=DIM, width=64,
                     anchor="w").pack(side="left", padx=(0, 6))
        self.chip_all = self._chip(self.groups_row, "Wszystkie", self._select_all_lights)
        for group in self.cfg["groups"]:
            self.group_chips[group["id"]] = self._chip(self.groups_row, group["name"],
                                                       lambda g=group["id"]: self._select_group(g))
        self._link_chip(self.groups_row, "+ Nowa grupa", lambda: self._open_group_editor(None))

        ctk.CTkLabel(self.chips_row, text="Światła:", font=self.f_norm, text_color=DIM, width=64,
                     anchor="w").pack(side="left", padx=(0, 6))
        for key, name in self._lights():
            self.chips[key] = self._chip(self.chips_row, " " + name, lambda k=key: self._toggle_target(k),
                                         image=self._dots[GREY])
        if not self.cfg["bulbs"]:
            self._link_chip(self.chips_row, "+ Dodaj żarówki", lambda: self._show_page("Urządzenia"))
        self._refresh_chips()

    @staticmethod
    def _style_chip(chip: ctk.CTkButton, selected: bool, **extra) -> None:
        chip.configure(fg_color=ACCENT if selected else CARD2, hover_color=ACCENT_HOVER if selected else CARD2_HOVER,
                       text_color=ON_ACCENT if selected else TEXT, **extra)

    def _selected_lights(self) -> set[str]:
        return {k for k, _ in self._lights() if self.cfg["targets"].get(k, True)}

    def _group_members(self, group: dict) -> set[str]:
        existing = {k for k, _ in self._lights()}
        return {m for m in group["members"] if m in existing}

    def _refresh_chips(self) -> None:
        selected = self._selected_lights()
        for key, chip in self.chips.items():
            state = (key in selected, self._light_status(key)[0])
            if self._chip_state.get(key) != state:
                self._chip_state[key] = state
                self._style_chip(chip, state[0], image=self._dots[state[1]])
        all_on = len(selected) == len(self._lights())
        if self.chip_all is not None and self._chip_state.get("__all") != all_on:
            self._chip_state["__all"] = all_on
            self._style_chip(self.chip_all, all_on)
        for group in self.cfg["groups"]:
            chip = self.group_chips.get(group["id"])
            members = self._group_members(group)
            sel = bool(members) and members == selected
            if chip is not None and self._chip_state.get("g:" + group["id"]) != sel:
                self._chip_state["g:" + group["id"]] = sel
                self._style_chip(chip, sel)
        if self.widget is not None:
            self.widget.refresh_selection()

    def _set_selection(self, keys: set[str]) -> None:
        """Zaznacza dokładnie te światła. Samo zaznaczenie nie zmienia ich koloru."""
        for key, _ in self._lights():
            self.cfg["targets"][key] = key in keys
        self._schedule_save()
        self._refresh_lights()

    def _toggle_target(self, key: str) -> None:
        self.cfg["targets"][key] = not self.cfg["targets"].get(key, True)
        self._schedule_save()
        self._refresh_lights()

    def _select_all_lights(self) -> None:
        self._set_selection({k for k, _ in self._lights()})

    def _select_group(self, group_id: str) -> None:
        group = next((g for g in self.cfg["groups"] if g["id"] == group_id), None)
        if group is not None:
            self._set_selection(self._group_members(group))

    # ---------------------------------------------------------------- Kolor
    def _build_color_page(self, page) -> None:
        page.grid_columnconfigure(1, weight=1)
        page.grid_rowconfigure(0, weight=1)

        left = self._card(page)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self._title(left, "Własny kolor")
        self.wheel = ColorWheel(left, int(196 * self.scale), self._on_wheel, on_release=self._schedule_save)
        self.wheel.pack(padx=26, pady=(2, 4))
        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(2, 4))
        self.swatch = ctk.CTkFrame(row, width=40, height=40, corner_radius=12, border_width=2, border_color=CARD2)
        self.swatch.pack(side="left")
        self.ent_hex = ctk.CTkEntry(row, width=112, height=38, font=ctk.CTkFont("Consolas", 14), justify="center",
                                    fg_color=CARD2, border_width=0, text_color=TEXT)
        self.ent_hex.pack(side="left", padx=10)
        self.ent_hex.bind("<Return>", self._on_hex)
        self.ent_hex.bind("<FocusOut>", self._on_hex)
        star = self._glyph(G_STAR, TEXT, 16)
        ctk.CTkButton(row, text=" Zapisz", image=star, compound="left", width=90, height=38, corner_radius=12,
                      font=self.f_norm, fg_color=CARD2, hover_color=CARD2_HOVER, text_color=TEXT,
                      command=self._add_favorite).pack(side="left")
        self._title(left, "Ulubione", "Prawy przycisk myszy usuwa.", pady=(12, 0))
        self.fav_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.fav_frame.pack(fill="x", padx=16, pady=(0, 14))
        self._render_favorites()

        right = self._card(page)
        right.grid(row=0, column=1, sticky="nsew")
        self._title(right, "Kolory")
        pal = ctk.CTkFrame(right, fg_color="transparent")
        pal.pack(fill="x", padx=14, pady=(4, 0))
        pal.grid_columnconfigure(tuple(range(3)), weight=1, uniform="pal")
        for i, (name, rgb) in enumerate(PALETTE):
            self._tile(pal, name, rgb, lambda c=rgb, n=name: self.apply_color(c, tile=n)).grid(
                row=i // 3, column=i % 3, sticky="ew", padx=5, pady=4)

        self._title(right, "Biel", "Żarówki świecą prawdziwą bielą, taśma RGB ją naśladuje.", pady=(14, 2))
        wh = ctk.CTkFrame(right, fg_color="transparent")
        wh.pack(fill="x", padx=14, pady=(6, 0))
        wh.grid_columnconfigure(tuple(range(4)), weight=1, uniform="white")
        for i, (name, kelvin) in enumerate(WHITES):
            self._tile(wh, name, P.kelvin_to_rgb(kelvin), lambda k=kelvin, n=name: self._on_white_tile(k, n)).grid(
                row=0, column=i, sticky="ew", padx=5, pady=5)
        kelvin = max(KELVIN_MIN, min(KELVIN_MAX, int(self.cfg["kelvin"])))
        self.sl_kelvin = self._slider_row(right, "Odcień bieli", KELVIN_MIN, KELVIN_MAX, kelvin, self._on_kelvin,
                                          fmt=lambda v: f"{v} K", steps=(KELVIN_MAX - KELVIN_MIN) // 100,
                                          pady=(10, 0))
        rgb = P.rgb_to_hex(P.kelvin_to_rgb(kelvin))
        self.sl_kelvin.configure(button_color=rgb, button_hover_color=rgb)

    def _tile(self, master, name: str, rgb: tuple[int, int, int], command) -> ctk.CTkButton:
        hx = P.rgb_to_hex(rgb)
        light = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] > 150
        b = ctk.CTkButton(master, text=name, height=48, corner_radius=14, fg_color=hx,
                          hover_color=_hex(_mix(rgb, (255, 255, 255), 0.2)),
                          text_color="#161616" if light else WHITE, font=self.f_tile,
                          border_width=3, border_color=CARD2, command=command)
        self.tiles[name] = b
        return b

    def _select_tile(self, name: str | None) -> None:
        if name == self.sel_tile:
            return
        if self.sel_tile in self.tiles:
            self.tiles[self.sel_tile].configure(border_color=CARD2)
        self.sel_tile = name
        if name in self.tiles:
            self.tiles[name].configure(border_color=TEXT)
        if self.widget is not None:
            self.widget.refresh_tile(name)

    def _render_favorites(self) -> None:
        for w in self.fav_frame.winfo_children():
            w.destroy()
        favs = self.cfg["favorites"]
        if not favs:
            ctk.CTkLabel(self.fav_frame, text="Brak - kliknij „Zapisz”, aby dodać bieżący kolor.", font=self.f_small,
                         text_color=DIM).pack(anchor="w", padx=4)
            return
        for i, hx in enumerate(favs):
            rgb = P.hex_to_rgb(hx) or (0, 0, 0)
            b = ctk.CTkButton(self.fav_frame, text="", width=34, height=34, corner_radius=10, fg_color=hx,
                              hover_color=hx, border_width=2, border_color=CARD2,
                              command=lambda c=rgb: self.apply_color(c))
            b.grid(row=i // 7, column=i % 7, padx=4, pady=4)
            b.bind("<Button-3>", lambda e, idx=i: self._remove_favorite(idx))

    # ---------------------------------------------------------------- Urządzenia
    def _build_devices_page(self, page) -> None:
        self.devices_body = ctk.CTkScrollableFrame(page, fg_color="transparent", scrollbar_button_color=CARD2,
                                                   scrollbar_button_hover_color=CARD2_HOVER)
        self.devices_body.pack(fill="both", expand=True)
        self._render_devices()

    def _render_devices(self) -> None:
        for w in self.devices_body.winfo_children():
            w.destroy()
        self.dev_rows = {}
        self._render_groups_card()
        card = self._card(self.devices_body)
        card.pack(fill="x", padx=(0, 4), pady=(16, 0))
        self._title(card, "Twoje światła", "Stan połączenia i włączanie każdego światła osobno.")
        lst = ctk.CTkFrame(card, fg_color="transparent")
        lst.pack(fill="x", padx=14, pady=(6, 0))
        lst.grid_columnconfigure((0, 1), weight=1, uniform="dev")

        strip_card, self.dev_rows["strip"] = self._device_card(lst, "strip", "Taśma LED", G_BT, 0, 0)
        btns = ctk.CTkFrame(strip_card, fg_color="transparent")
        btns.grid(row=2, column=1, columnspan=2, sticky="w", pady=(8, 14))
        self.btn_connect = ctk.CTkButton(btns, text="Połącz", width=100, height=32, corner_radius=10,
                                         font=self.f_norm, command=self._toggle_connection)
        self.btn_connect.pack(side="left")
        ctk.CTkButton(btns, text="Szukaj taśmy", width=110, height=32, corner_radius=10, font=self.f_norm,
                      fg_color=CARD, hover_color=CARD2_HOVER, text_color=TEXT,
                      command=self.open_scanner).pack(side="left", padx=8)

        for i, info in enumerate(self.cfg["bulbs"], start=1):
            _, self.dev_rows[info["id"]] = self._device_card(lst, info["id"], info["name"], G_BULB, i // 2, i % 2)

        if not self.cfg["bulbs"]:
            add = ctk.CTkFrame(lst, fg_color=CARD2, corner_radius=16)
            add.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
            inner = ctk.CTkFrame(add, fg_color="transparent")
            inner.pack(expand=True, pady=16)
            big = self._glyph(G_BULB, ACCENT, 34)
            if big:
                ctk.CTkLabel(inner, text="", image=big).pack()
            ctk.CTkLabel(inner, text="Żarówki Wi-Fi", font=self.f_head, text_color=TEXT).pack(pady=(4, 0))
            ctk.CTkLabel(inner, text="Smart Life, Tuya Smart", font=self.f_small, text_color=DIM).pack()
            ctk.CTkButton(inner, text="Dodaj żarówki", height=34, corner_radius=10, font=self.f_norm,
                          fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self._open_tuya_login).pack(pady=(10, 0))
            ctk.CTkFrame(card, fg_color="transparent", height=12).pack()
        else:
            actions = ctk.CTkFrame(card, fg_color="transparent")
            actions.pack(fill="x", padx=20, pady=(8, 18))

            def small_button(text, command, side="left", hover=CARD2_HOVER):
                ctk.CTkButton(actions, text=text, height=36, corner_radius=12, font=self.f_norm, fg_color=CARD2,
                              hover_color=hover, text_color=TEXT, command=command).pack(side=side, padx=(0, 8))

            small_button("Szukaj żarówek w sieci", lambda: self.hub.request_discovery(force=True))
            small_button("Pobierz klucze ponownie", self._open_tuya_login)
            small_button("Usuń żarówki", self._remove_bulbs, side="right", hover=RED_HOVER)
        self._update_connect_button()
        self._refresh_lights()

    # ---------------------------------------------------------------- grupy
    def _render_groups_card(self) -> None:
        card = self._card(self.devices_body)
        card.pack(fill="x", padx=(0, 4))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(18, 0))
        ctk.CTkLabel(head, text="Grupy", font=self.f_head, text_color=TEXT, anchor="w").pack(side="left")
        ctk.CTkButton(head, text="+ Nowa grupa", height=34, corner_radius=12, font=self.f_norm, fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, command=lambda: self._open_group_editor(None)).pack(side="right")
        self._autowrap(ctk.CTkLabel(card, text="Grupa to kilka świateł, którym zmieniasz kolor razem. Wybierz ją "
                                               "u góry w rzędzie „Grupy”, a potem kliknij kolor.",
                                    font=self.f_small, text_color=DIM, anchor="w", justify="left")).pack(
            fill="x", padx=20, pady=(4, 4))
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=14, pady=(4, 16))
        grid.grid_columnconfigure((0, 1, 2), weight=1, uniform="groups")
        if not self.cfg["groups"]:
            ctk.CTkLabel(grid, text="Nie masz jeszcze grup - kliknij „+ Nowa grupa”, np. „Salon” albo „Biurko”.",
                         font=self.f_norm, text_color=DIM).grid(row=0, column=0, columnspan=3, sticky="w", padx=6,
                                                                pady=(4, 6))
            return
        names = dict(self._lights())
        for i, group in enumerate(self.cfg["groups"]):
            tile = ctk.CTkFrame(grid, fg_color=CARD2, corner_radius=16)
            tile.grid(row=i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)
            ctk.CTkLabel(tile, text=group["name"], font=self.f_head, text_color=TEXT, anchor="w").pack(
                fill="x", padx=14, pady=(12, 0))
            members = [names[m] for m in group["members"] if m in names]
            self._autowrap(ctk.CTkLabel(tile, text=", ".join(members) if members else "brak świateł",
                                        font=self.f_small, text_color=DIM, anchor="w", justify="left"),
                           padx=14).pack(fill="x", padx=14)
            btns = ctk.CTkFrame(tile, fg_color="transparent")
            btns.pack(fill="x", padx=12, pady=(8, 12))
            ctk.CTkButton(btns, text="Wybierz", width=80, height=30, corner_radius=10, font=self.f_small,
                          fg_color=ACCENT, hover_color=ACCENT_HOVER,
                          command=lambda g=group["id"]: (self._select_group(g), self._show_page("Kolor"))).pack(
                side="left")
            ctk.CTkButton(btns, text="Edytuj", width=70, height=30, corner_radius=10, font=self.f_small,
                          fg_color=CARD, hover_color=CARD2_HOVER, text_color=TEXT,
                          command=lambda g=group["id"]: self._open_group_editor(g)).pack(side="left", padx=6)

    def _open_group_editor(self, group_id: str | None) -> None:
        if self.group_win is not None and self.group_win.winfo_exists():
            self.group_win.destroy()
        group = next((g for g in self.cfg["groups"] if g["id"] == group_id), None)
        lights = self._lights()
        # nowa grupa: domyślnie światła zaznaczone teraz u góry
        members = set(group["members"]) if group else self._selected_lights()

        w = ctk.CTkToplevel(self, fg_color=BG)
        w.title("Grupa świateł")
        height = 300 + 42 * len(lights)
        w.geometry(f"420x{height}+{self.winfo_rootx() + 320}+{self.winfo_rooty() + 120}")
        w.resizable(False, False)
        w.transient(self)
        if self._ico:
            w.after(250, lambda: w.iconbitmap(self._ico))
        w.after(150, w.lift)
        w.after(200, w.focus_force)
        self.group_win = w

        ctk.CTkLabel(w, text="Edytuj grupę" if group else "Nowa grupa", font=self.f_title, text_color=TEXT,
                     anchor="w").pack(fill="x", padx=20, pady=(18, 10))
        ctk.CTkLabel(w, text="Nazwa", font=self.f_norm, text_color=DIM, anchor="w").pack(fill="x", padx=20)
        ent = ctk.CTkEntry(w, placeholder_text="np. Salon", height=38, font=self.f_norm, fg_color=CARD,
                           border_width=0, text_color=TEXT)
        if group:
            ent.insert(0, group["name"])
        ent.pack(fill="x", padx=20, pady=(4, 14))
        ctk.CTkLabel(w, text="Światła w grupie", font=self.f_norm, text_color=DIM, anchor="w").pack(fill="x", padx=20)
        box = ctk.CTkFrame(w, fg_color=CARD, corner_radius=14)
        box.pack(fill="x", padx=20, pady=(4, 6))
        checks = {}
        for key, name in lights:
            cb = ctk.CTkCheckBox(box, text=name, font=self.f_norm, text_color=TEXT, fg_color=ACCENT,
                                 hover_color=ACCENT_HOVER, checkbox_width=20, checkbox_height=20)
            if key in members:
                cb.select()
            cb.pack(anchor="w", padx=14, pady=8)
            checks[key] = cb
        err = ctk.CTkLabel(w, text="", font=self.f_small, text_color=RED, anchor="w")
        err.pack(fill="x", padx=20)

        def save() -> None:
            name = ent.get().strip()
            chosen = [k for k, cb in checks.items() if cb.get()]
            if not name:
                err.configure(text="Wpisz nazwę grupy.")
                return
            if not chosen:
                err.configure(text="Zaznacz przynajmniej jedno światło.")
                return
            if group:
                group["name"], group["members"] = name, chosen
            else:
                self.cfg["groups"].append({"id": uuid.uuid4().hex[:8], "name": name, "members": chosen})
            self._groups_changed()
            w.destroy()

        def delete() -> None:
            from tkinter import messagebox

            if messagebox.askyesno("ELK LED", f"Usunąć grupę „{group['name']}”?\n\nŚwiatła zostaną bez zmian.",
                                   parent=w):
                self.cfg["groups"] = [g for g in self.cfg["groups"] if g["id"] != group_id]
                self._groups_changed()
                w.destroy()

        btns = ctk.CTkFrame(w, fg_color="transparent")
        btns.pack(fill="x", side="bottom", padx=20, pady=(6, 20))
        ctk.CTkButton(btns, text="Zapisz", width=110, height=38, corner_radius=12, font=self.f_norm,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER, command=save).pack(side="right")
        ctk.CTkButton(btns, text="Anuluj", width=90, height=38, corner_radius=12, font=self.f_norm, fg_color=CARD2,
                      hover_color=CARD2_HOVER, text_color=TEXT, command=w.destroy).pack(side="right", padx=8)
        if group:
            ctk.CTkButton(btns, text="Usuń grupę", width=110, height=38, corner_radius=12, font=self.f_norm,
                          fg_color=CARD2, hover_color=RED_HOVER, text_color=TEXT, command=delete).pack(side="left")
        ent.bind("<Return>", lambda e: save())
        if not group:
            w.after(250, ent.focus_set)

    def _groups_changed(self) -> None:
        self._save_now()
        self._render_devices()
        self._render_chips()

    def _device_card(self, master, key: str, title: str, glyph: str, row: int, col: int) -> tuple:
        card = ctk.CTkFrame(master, fg_color=CARD2, corner_radius=16)
        card.grid(row=row, column=col, sticky="nsew", padx=6, pady=6)
        card.grid_columnconfigure(1, weight=1)
        img = self._glyph(glyph, TEXT, 24)
        ctk.CTkLabel(card, text="" if img else "●", image=img, width=46, height=46, fg_color=CARD,
                     corner_radius=14).grid(row=0, column=0, rowspan=2, padx=(14, 12), pady=(14, 14), sticky="n")
        ctk.CTkLabel(card, text=title, font=self.f_head, text_color=TEXT, anchor="w", height=22).grid(
            row=0, column=1, sticky="sew", pady=(14, 0))
        stat = ctk.CTkFrame(card, fg_color="transparent")
        stat.grid(row=1, column=1, sticky="nw")
        dot = ctk.CTkLabel(stat, text="●", font=ctk.CTkFont("Segoe UI", 11), text_color=GREY, width=10, height=16)
        dot.pack(side="left")
        sub = ctk.CTkLabel(stat, text="", font=self.f_small, text_color=DIM, anchor="w", height=16)
        sub.pack(side="left", padx=(5, 0))
        sw = ctk.CTkSwitch(card, text="", width=46, progress_color=SWITCH_ON,
                           command=lambda: self._on_device_switch(key, sw))
        sw.grid(row=0, column=2, rowspan=2, padx=(6, 12), pady=(14, 0), sticky="n")
        return card, {"dot": dot, "sub": sub, "sw": sw, "state": None}

    @staticmethod
    def _set_row(row: dict, dot: str, sub: str, is_on: bool | None) -> None:
        state = (dot, sub, is_on)
        if row["state"] == state:
            return
        row["state"] = state
        row["dot"].configure(text_color=dot)
        row["sub"].configure(text=sub)
        if is_on is not None:
            if is_on:
                row["sw"].select()
            else:
                row["sw"].deselect()

    def _refresh_lights(self) -> None:
        """Odświeża stan świateł w: przyciskach u góry, kartach Urządzeń i pasku bocznym."""
        for key, row in self.dev_rows.items():
            color, text = self._light_status(key)
            if key == "strip":
                extra = f"{self.cfg['name']} · " if self.cfg["name"] else ""
                self._set_row(row, color, extra + text, self.strip_on)
            else:
                bulb = self.hub.bulbs.get(key)
                if bulb is not None:
                    self._set_row(row, color, (f"{bulb.ip} · " if bulb.ip else "") + text, bulb.is_on)
        self._refresh_chips()
        self._update_sidebar_status()

    def _update_sidebar_status(self) -> None:
        strip = self._light_status("strip")
        bulbs = list(self.hub.bulbs.values())
        if bulbs:
            online = sum(1 for b in bulbs if b.online)
            bulb_state = (GREEN if online == len(bulbs) else AMBER if online else GREY, f"{online}/{len(bulbs)} w sieci")
        else:
            bulb_state = (GREY, "brak")
        for key, value in (("strip", strip), ("bulbs", bulb_state)):
            if self._sb_cache.get(key) != value:
                self._sb_cache[key] = value
                dot, label = self.sb_rows[key]
                dot.configure(text_color=value[0])
                label.configure(text=value[1])
        if self.widget is not None:
            self.widget.refresh_status(strip, bulb_state, bool(bulbs))

    def _on_device_switch(self, key: str, sw: ctk.CTkSwitch) -> None:
        on = bool(sw.get())
        if key == "strip":
            self.strip_on = on
            self._feedback(self.ctrl.power(on))
        else:
            bulb = self.hub.bulbs.get(key)
            if bulb is not None:
                bulb.power(on)
        self._refresh_lights()

    def _remove_bulbs(self) -> None:
        from tkinter import messagebox

        if not messagebox.askyesno("ELK LED", "Usunąć żarówki z tej aplikacji?\n\nIch klucze zostaną skasowane z "
                                              "komputera. W telefonie i w Google Home nic się nie zmieni.",
                                   parent=self):
            return
        self.hub.set_bulbs([])
        for info in self.cfg["bulbs"]:
            self.cfg["targets"].pop(info["id"], None)
        self.cfg["bulbs"] = []
        for group in self.cfg["groups"]:  # w grupach zostaje tylko taśma
            group["members"] = [m for m in group["members"] if m == "strip"]
        self._save_now()
        self._render_devices()
        self._render_chips()

    def _handle_bulb_event(self, ev: tuple) -> None:
        kind = ev[0]
        if kind == "bulb_ip":
            for info in self.cfg["bulbs"]:
                if info["id"] == ev[1] and (info.get("ip") != ev[2] or info.get("version") != ev[3]):
                    info["ip"], info["version"] = ev[2], ev[3]
                    self._schedule_save()
        elif kind == "bulb_log":
            self._log(ev[1])
        self._refresh_lights()

    # ---------------------------------------------------------------- Timer
    def _build_timer_page(self, page) -> None:
        page.grid_columnconfigure((0, 1), weight=1, uniform="timer")
        page.grid_rowconfigure(0, weight=1)

        left = self._card(page)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self._title(left, "Wyłącznik czasowy",
                    "Wyłącza zaznaczone światła po wybranym czasie. Aplikacja musi być włączona.")
        choice = f"{self.cfg['sleep_minutes']} min"
        self.seg_sleep = self._segmented(left, SLEEP_CHOICES, self._on_sleep_choice)
        self.seg_sleep.set(choice if choice in SLEEP_CHOICES else "30 min")
        self.seg_sleep.pack(fill="x", padx=20, pady=(10, 0))
        self.lbl_sleep = ctk.CTkLabel(left, text="", font=ctk.CTkFont("Segoe UI", 44, "bold"), text_color=DIM)
        self.lbl_sleep.pack(pady=(26, 0))
        self.lbl_sleep_sub = ctk.CTkLabel(left, text="", font=self.f_small, text_color=DIM)
        self.lbl_sleep_sub.pack()
        self.btn_sleep = ctk.CTkButton(left, text="Start", height=44, corner_radius=14, font=self.f_head,
                                       command=self._toggle_sleep, fg_color=ACCENT, hover_color=ACCENT_HOVER)
        self.btn_sleep.pack(fill="x", padx=20, pady=(22, 20))
        self.after(10, self._tick_sleep)

        right = self._card(page)
        right.grid(row=0, column=1, sticky="nsew")
        self._title(right, "Harmonogram taśmy",
                    "Sterownik taśmy sam ją włączy lub wyłączy o podanej godzinie - także przy wyłączonym "
                    "komputerze. Zegar sterownika jest ustawiany przy każdym połączeniu.")
        self.sched_widgets = {}
        for kind, title in (("sched_on", "Włącz o"), ("sched_off", "Wyłącz o")):
            data = self.cfg[kind]
            box = ctk.CTkFrame(right, fg_color=CARD2, corner_radius=14)
            box.pack(fill="x", padx=18, pady=5)
            top = ctk.CTkFrame(box, fg_color="transparent")
            top.pack(fill="x", padx=12, pady=(10, 2))
            sw = ctk.CTkSwitch(top, text=title, font=self.f_norm, text_color=TEXT, progress_color=SWITCH_ON)
            if data["enabled"]:
                sw.select()
            sw.pack(side="left")
            ent = ctk.CTkEntry(top, width=76, height=32, justify="center", font=ctk.CTkFont("Consolas", 14),
                               fg_color=CARD, border_width=0, text_color=TEXT)
            ent.insert(0, f"{data['hour']:02d}:{data['minute']:02d}")
            ent.pack(side="right")
            days = ctk.CTkFrame(box, fg_color="transparent")
            days.pack(fill="x", padx=10, pady=(4, 10))
            days.grid_columnconfigure(tuple(range(7)), weight=1, uniform="days")
            checks = []
            for i, (bit, name) in enumerate(zip(P.WEEKDAY_BITS, P.WEEKDAY_NAMES)):
                cb = ctk.CTkCheckBox(days, text=name, width=40, checkbox_width=18, checkbox_height=18,
                                     font=self.f_small, text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT_HOVER)
                if data["days"] & bit:
                    cb.select()
                cb.grid(row=0, column=i, sticky="w")
                checks.append(cb)
            self.sched_widgets[kind] = (sw, ent, checks)
        row2 = ctk.CTkFrame(right, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=(12, 18))
        ctk.CTkButton(row2, text="Zapisz w sterowniku", height=40, corner_radius=12, font=self.f_norm,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self._send_schedule).pack(side="left")
        self.lbl_sched = ctk.CTkLabel(row2, text="", font=self.f_small, text_color=DIM)
        self.lbl_sched.pack(side="left", padx=12)

    # ---------------------------------------------------------------- Ustawienia
    def _build_settings_page(self, page) -> None:
        page.grid_columnconfigure((0, 1), weight=1, uniform="settings")
        page.grid_rowconfigure(0, weight=1)

        left = self._card(page)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self._title(left, "Taśma LED")
        self.lbl_saved = ctk.CTkLabel(left, text="", font=self.f_norm, text_color=DIM, anchor="w")
        self.lbl_saved.pack(fill="x", padx=20)
        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(10, 2))
        ctk.CTkButton(row, text="Szukaj taśmy", height=38, corner_radius=12, font=self.f_norm,
                      command=self.open_scanner, fg_color=ACCENT, hover_color=ACCENT_HOVER).pack(side="left")
        ctk.CTkButton(row, text="Zapomnij", height=38, width=100, corner_radius=12, font=self.f_norm, fg_color=CARD2,
                      hover_color=CARD2_HOVER, text_color=TEXT, command=self._forget_device).pack(side="left", padx=8)
        self.sw_auto = ctk.CTkSwitch(left, text="Łącz automatycznie przy starcie", font=self.f_norm, text_color=TEXT,
                                     progress_color=SWITCH_ON, command=self._on_auto_connect)
        if self.cfg["auto_connect"]:
            self.sw_auto.select()
        self.sw_auto.pack(anchor="w", padx=20, pady=(14, 2))

        self._title(left, "Wariant protokołu",
                    "Zostaw „Automatycznie”. Zmień tylko, jeśli taśma łączy się, ale nie reaguje na polecenia.",
                    pady=(22, 2))
        self.variant_labels = {"Automatycznie": "auto", **{v.label: k for k, v in P.VARIANTS.items()}}
        current = next((lbl for lbl, k in self.variant_labels.items() if k == self.cfg["variant"]), "Automatycznie")
        self.opt_variant = ctk.CTkOptionMenu(left, values=list(self.variant_labels), command=self._on_variant,
                                             font=self.f_norm, height=34, fg_color=CARD2, button_color=CARD2_HOVER,
                                             button_hover_color=SELECTED_HOVER, text_color=TEXT)
        self.opt_variant.set(current)
        self.opt_variant.pack(fill="x", padx=20, pady=(6, 0))

        self._title(left, "Widget na pulpicie",
                    "Mały panel z włącznikiem, jasnością, grupami i kolorami. Przeciągnij go za nagłówek.",
                    pady=(22, 2))
        self.sw_widget = ctk.CTkSwitch(left, text="Pokaż widget", font=self.f_norm, text_color=TEXT,
                                       progress_color=SWITCH_ON, command=self._on_widget_switch)
        if self.cfg["widget"]:
            self.sw_widget.select()
        self.sw_widget.pack(anchor="w", padx=20, pady=(6, 2))
        self.sw_topmost = ctk.CTkSwitch(left, text="Zawsze na wierzchu (zamiast na pulpicie)", font=self.f_norm,
                                        text_color=TEXT, progress_color=SWITCH_ON, command=self._on_topmost_switch)
        if self.cfg["widget_topmost"]:
            self.sw_topmost.select()
        self.sw_topmost.pack(anchor="w", padx=20, pady=2)
        self.sw_autostart = ctk.CTkSwitch(left, text="Uruchamiaj z Windows (sam widget)", font=self.f_norm,
                                          text_color=TEXT, progress_color=SWITCH_ON, command=self._on_autostart_switch)
        if system.autostart_enabled():
            self.sw_autostart.select()
        self.sw_autostart.pack(anchor="w", padx=20, pady=(2, 20))

        right = self._card(page)
        right.grid(row=0, column=1, sticky="nsew")
        self._title(right, "Wygląd")
        self.seg_theme = self._segmented(right, THEMES, self._on_theme)
        self.seg_theme.set(self.cfg["theme"] if self.cfg["theme"] in THEMES else "Ciemny")
        self.seg_theme.pack(fill="x", padx=20, pady=(6, 0))
        self._title(right, "Telefon", "Przenieś taśmę, żarówki i grupy do aplikacji ELK LED na Androida.",
                    pady=(22, 2))
        ctk.CTkButton(right, text="Pokaż kod dla telefonu", height=38, corner_radius=12, font=self.f_norm,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self.open_phone_code).pack(
            anchor="w", padx=20, pady=(8, 0))
        self._title(right, "Dziennik", pady=(22, 6))
        self.txt_log = ctk.CTkTextbox(right, font=ctk.CTkFont("Consolas", 11), fg_color=CARD2, text_color=TEXT,
                                      wrap="word", corner_radius=12)
        self.txt_log.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.txt_log.configure(state="disabled")
        self._update_saved_label()

    # ================================================================ kod dla telefonu
    def open_phone_code(self) -> None:
        if not self.cfg["bulbs"] and not self.cfg["address"]:
            self._toast("Najpierw dodaj światła")
            return
        code = transfer_code(self.cfg)
        if len(code) > MAX_LENGTH:
            self._toast("Za dużo świateł na jeden kod")
            return
        if self.phone_win is not None and self.phone_win.winfo_exists():
            self.phone_win.destroy()  # światła mogły się zmienić, więc kod powstaje od nowa
        w = ctk.CTkToplevel(self, fg_color=BG)
        w.title("Kod dla telefonu")
        w.geometry(f"460x600+{self.winfo_rootx() + 300}+{self.winfo_rooty() + 40}")
        w.resizable(False, False)
        w.transient(self)
        if self._ico:
            w.after(250, lambda: w.iconbitmap(self._ico))
        w.after(150, w.lift)
        w.after(200, w.focus_force)
        self.phone_win = w
        ctk.CTkLabel(w, text="Zeskanuj w telefonie", font=self.f_title, text_color=TEXT, anchor="w").pack(
            fill="x", padx=20, pady=(18, 4))
        ctk.CTkLabel(w, text="W aplikacji ELK LED na telefonie wejdź w Urządzenia i dotknij "
                             "„Skanuj kod z komputera”.", font=self.f_norm, text_color=TEXT, anchor="w",
                     justify="left", wraplength=420).pack(fill="x", padx=20)
        self._phone_image = ctk.CTkImage(_qr_image(code, border=4), size=(420, 420))
        ctk.CTkLabel(w, text="", image=self._phone_image).pack(pady=16)
        ctk.CTkLabel(w, text="W kodzie są klucze żarówek. Nie rób mu zdjęć i nikomu go nie wysyłaj.",
                     font=self.f_small, text_color=DIM, anchor="w", justify="left", wraplength=420).pack(
            fill="x", padx=20)

    # ================================================================ okno wyszukiwania taśmy
    def open_scanner(self) -> None:
        if self.scan_window is not None and self.scan_window.winfo_exists():
            self.scan_window.deiconify()
            self.scan_window.lift()
            self.scan_window.focus_force()
            return
        w = ctk.CTkToplevel(self, fg_color=BG)
        w.title("Wyszukiwanie urządzeń")
        w.geometry(f"440x500+{self.winfo_rootx() + 280}+{self.winfo_rooty() + 90}")
        w.transient(self)
        if self._ico:
            w.after(250, lambda: w.iconbitmap(self._ico))
        w.after(150, w.lift)
        w.after(200, w.focus_force)
        self.scan_window = w

        head = ctk.CTkFrame(w, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(16, 4))
        ctk.CTkLabel(head, text="Taśmy LED w pobliżu", font=self.f_title, text_color=TEXT).pack(side="left")
        self.btn_rescan = ctk.CTkButton(head, text="Skanuj", width=96, height=36, corner_radius=12, font=self.f_norm,
                                        fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self._start_scan)
        self.btn_rescan.pack(side="right")
        self.lbl_scan = ctk.CTkLabel(w, text="", font=self.f_small, text_color=DIM, anchor="w")
        self.lbl_scan.pack(fill="x", padx=18)
        self.scan_list = ctk.CTkScrollableFrame(w, fg_color=CARD, corner_radius=16)
        self.scan_list.pack(fill="both", expand=True, padx=16, pady=6)
        self.chk_all = ctk.CTkCheckBox(w, text="Pokaż wszystkie urządzenia Bluetooth", font=self.f_small,
                                       text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                       checkbox_width=18, checkbox_height=18, command=self._on_show_all)
        if self.cfg["show_all_devices"]:
            self.chk_all.select()
        self.chk_all.pack(anchor="w", padx=18, pady=(0, 4))
        ctk.CTkLabel(w, text="Sterownik przyjmuje tylko jedno połączenie naraz - jeśli taśmy nie widać, "
                            "zamknij aplikację na telefonie.", font=self.f_small, text_color=DIM, anchor="w",
                     justify="left", wraplength=400).pack(fill="x", padx=18, pady=(0, 14))
        self._render_scan_results()
        self._start_scan()

    def _start_scan(self) -> None:
        if self.scanning:
            return
        self.scanning = True
        self.ctrl.scan(6.0)

    def _on_show_all(self) -> None:
        self.cfg["show_all_devices"] = bool(self.chk_all.get())
        self._schedule_save()
        self._render_scan_results()

    def _render_scan_results(self) -> None:
        if self.scan_window is None or not self.scan_window.winfo_exists():
            return
        self.btn_rescan.configure(state="disabled" if self.scanning else "normal",
                                  text="Szukam…" if self.scanning else "Skanuj")
        for child in self.scan_list.winfo_children():
            child.destroy()
        show_all = bool(self.cfg["show_all_devices"])
        items = [d for d in self.scan_results if show_all or P.is_known_name(d["name"])]
        if self.scanning and not items:
            self.lbl_scan.configure(text="Szukam urządzeń… (ok. 6 s)")
        elif not items:
            self.lbl_scan.configure(text="Nie znaleziono taśm LED. Sprawdź zasilanie taśmy i spróbuj ponownie.")
        else:
            self.lbl_scan.configure(text=f"Znaleziono: {len(items)}" + (" · szukam dalej…" if self.scanning else ""))
        for d in items:
            row = ctk.CTkFrame(self.scan_list, fg_color=CARD2, corner_radius=12)
            row.pack(fill="x", pady=4, padx=2)
            txt = ctk.CTkFrame(row, fg_color="transparent")
            txt.pack(side="left", fill="x", expand=True, padx=12, pady=8)
            ctk.CTkLabel(txt, text=d["name"] or "(bez nazwy)", font=self.f_head, text_color=TEXT, anchor="w",
                         height=18).pack(fill="x")
            bars = "▂▄▆█"[: max(1, min(4, (d["rssi"] + 100) // 12))]
            ctk.CTkLabel(txt, text=f"{d['address']}   {bars} {d['rssi']} dBm", font=self.f_small, text_color=DIM,
                         anchor="w", height=14).pack(fill="x")
            is_current = d["address"] == self.cfg["address"] and self.conn_state == "connected"
            ctk.CTkButton(row, text="Połączono" if is_current else "Połącz", width=96, height=34, corner_radius=10,
                          font=self.f_norm, state="disabled" if is_current else "normal",
                          fg_color=ACCENT, hover_color=ACCENT_HOVER,
                          command=lambda dev=d: self._connect_to(dev)).pack(side="right", padx=10)

    def _connect_to(self, dev: dict) -> None:
        self.cfg["address"], self.cfg["name"] = dev["address"], dev["name"]
        self._save_now()
        self._update_saved_label()
        self.ctrl.connect(dev["address"], dev["name"])
        if self.scan_window is not None and self.scan_window.winfo_exists():
            self.scan_window.destroy()
        self.scan_window = None

    # ================================================================ logowanie Tuya (kod QR)
    def _open_tuya_login(self) -> None:
        if self.login_win is not None and self.login_win.winfo_exists():
            self.login_win.lift()
            self.login_win.focus_force()
            return
        w = ctk.CTkToplevel(self, fg_color=BG)
        w.title("Połącz konto Tuya")
        w.geometry(f"460x680+{self.winfo_rootx() + 300}+{self.winfo_rooty() + 40}")
        w.transient(self)
        if self._ico:
            w.after(250, lambda: w.iconbitmap(self._ico))
        w.after(150, w.lift)
        w.after(200, w.focus_force)
        w.protocol("WM_DELETE_WINDOW", self._close_login)
        self.login_win = w

        ctk.CTkLabel(w, text="Pobierz klucze żarówek", font=self.f_title, text_color=TEXT, anchor="w").pack(
            fill="x", padx=20, pady=(18, 4))
        steps = ("1. Otwórz w telefonie aplikację z żarówkami (Smart Life lub Tuya Smart).\n"
                 "2. Wejdź w: Ja → ⚙ Ustawienia → Konto i bezpieczeństwo → Kod użytkownika.\n"
                 "3. Przepisz ten kod poniżej i kliknij „Pokaż kod QR”.")
        ctk.CTkLabel(w, text=steps, font=self.f_norm, text_color=TEXT, anchor="w", justify="left",
                     wraplength=420).pack(fill="x", padx=20, pady=(2, 12))
        row = ctk.CTkFrame(w, fg_color="transparent")
        row.pack(fill="x", padx=20)
        self.ent_user_code = ctk.CTkEntry(row, placeholder_text="kod użytkownika", font=self.f_norm, height=38,
                                          fg_color=CARD, border_width=0, text_color=TEXT)
        if self.cfg["tuya_user_code"]:
            self.ent_user_code.insert(0, self.cfg["tuya_user_code"])
        self.ent_user_code.pack(side="left", fill="x", expand=True)
        self.ent_user_code.bind("<Return>", lambda e: self._login_start())
        self.btn_login = ctk.CTkButton(row, text="Pokaż kod QR", width=136, height=38, corner_radius=12,
                                       font=self.f_norm, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                       command=self._login_start)
        self.btn_login.pack(side="right", padx=(8, 0))
        self.lbl_qr = ctk.CTkLabel(w, text="", width=256, height=256, fg_color=CARD, corner_radius=16)
        self.lbl_qr.pack(pady=16)
        self.lbl_login = ctk.CTkLabel(w, text="", font=self.f_norm, text_color=DIM, anchor="w", justify="left",
                                      wraplength=420)
        self.lbl_login.pack(fill="x", padx=20)
        ctk.CTkLabel(w, text="Setti+ nie obsługuje tego logowania (po zeskanowaniu pokazuje komunikat "
                             "o „przeznaczonej do tego aplikacji”). Przenieś wtedy żarówki do aplikacji Smart Life "
                             "lub Tuya Smart i użyj jej kodu użytkownika.\n"
                             "Klucze zapisują się tylko na tym komputerze, a sterowanie odbywa się lokalnie, "
                             "bez chmury.", font=self.f_small, text_color=DIM, anchor="w", justify="left",
                     wraplength=420).pack(side="bottom", fill="x", padx=20, pady=(0, 18))

    def _close_login(self) -> None:
        if self.login is not None:
            self.login.cancelled = True
            self.login = None
        if self.login_win is not None and self.login_win.winfo_exists():
            self.login_win.destroy()
        self.login_win = None

    def _login_start(self) -> None:
        code = self.ent_user_code.get().strip()
        if not code:
            self.lbl_login.configure(text="Wpisz kod użytkownika z aplikacji.", text_color=RED)
            return
        self.cfg["tuya_user_code"] = code
        self._schedule_save()
        if self.login is not None:
            self.login.cancelled = True
        try:
            self.login = login = TuyaLogin()
        except Exception as exc:
            self.lbl_login.configure(text=f"Błąd: {exc}", text_color=RED)
            return
        self.btn_login.configure(state="disabled")
        self.lbl_qr.configure(image=None)
        self.lbl_login.configure(text="Łączę z chmurą Tuya…", text_color=DIM)
        threading.Thread(target=self._login_worker, args=(login, code), name="tuya-login", daemon=True).start()

    def _login_worker(self, login: TuyaLogin, code: str) -> None:
        def post(*ev) -> None:
            self.ui_events.put(ev)

        try:
            post("login_qr", login, login.request_qr(code))
            deadline = time.monotonic() + 180
            info = None
            while not login.cancelled and time.monotonic() < deadline:
                time.sleep(2)
                info = login.poll()
                if info:
                    break
            if login.cancelled:
                return
            if not info:
                post("login_error", login, "Minął czas na zeskanowanie kodu - kliknij „Spróbuj ponownie”.")
                return
            post("login_status", login, "Zalogowano. Pobieram listę żarówek i ich klucze…")
            post("login_done", login, login.fetch_bulbs(info))
        except Exception as exc:
            post("login_error", login, f"Nie udało się: {exc}")

    def _handle_ui_event(self, ev: tuple) -> None:
        kind, login = ev[0], ev[1]
        if login is not self.login or self.login_win is None or not self.login_win.winfo_exists():
            return
        if kind == "login_qr":
            self._qr_image = ctk.CTkImage(_qr_image(ev[2]), size=(236, 236))
            self.lbl_qr.configure(image=self._qr_image)
            self.lbl_login.configure(text_color=TEXT, text="Zeskanuj ten kod aplikacją w telefonie (ikona skanera "
                                                           "w prawym górnym rogu ekranu głównego) i potwierdź "
                                                           "logowanie. Kod jest ważny ok. 3 minuty.")
            self.btn_login.configure(state="normal", text="Nowy kod")
        elif kind == "login_status":
            self.lbl_login.configure(text=ev[2], text_color=TEXT)
        elif kind == "login_error":
            self.lbl_login.configure(text=ev[2], text_color=RED)
            self.btn_login.configure(state="normal", text="Spróbuj ponownie")
        elif kind == "login_done":
            self._apply_login(ev[2])

    def _apply_login(self, bulbs: list[dict]) -> None:
        if not bulbs:
            self.lbl_login.configure(text="Zalogowano, ale na tym koncie nie ma żadnych żarówek Wi-Fi.",
                                     text_color=RED)
            self.btn_login.configure(state="normal", text="Spróbuj ponownie")
            return
        old = {b["id"]: b for b in self.cfg["bulbs"]}
        for b in bulbs:
            prev = old.get(b["id"])
            if prev:
                b["ip"], b["version"] = prev.get("ip"), prev.get("version")
            self.cfg["targets"].setdefault(b["id"], True)
        self.cfg["bulbs"] = bulbs
        self._save_now()
        self.hub.set_bulbs(bulbs)
        self._render_devices()
        self._render_chips()
        self._log("Dodano żarówki: " + ", ".join(b["name"] for b in bulbs))
        self._close_login()
        self._show_page("Urządzenia")

    # ================================================================ zdarzenia
    def _poll(self) -> None:
        for source, handler in ((self.ctrl.events, self._handle_event),
                                (self.hub.events, self._handle_bulb_event),
                                (self.ui_events, self._handle_ui_event),
                                (self.app_events, self._handle_app_event)):
            try:
                while not self._closing:
                    handler(source.get_nowait())
            except queue.Empty:
                pass
        if not self._closing:
            self.after(50, self._poll)

    def _handle_event(self, ev: tuple) -> None:
        kind = ev[0]
        if kind == "state":
            self._set_state_ui(ev[1], ev[2])
        elif kind == "log":
            self._log(ev[1])
        elif kind == "scan_started":
            self.scanning = True
            self._render_scan_results()
        elif kind == "scan_done":
            self.scanning = False
            self.scan_results = ev[1]
            self._render_scan_results()
        elif kind == "scan_error":
            self.scanning = False
            self._log(f"Skanowanie nieudane: {ev[1]}")
            self._render_scan_results()
            if self.scan_window is not None and self.scan_window.winfo_exists():
                self.lbl_scan.configure(text=f"Błąd: {ev[1]}")

    def _set_state_ui(self, state: str, info: str) -> None:
        self.conn_state = state
        if state == "connected" and self.ctrl.name and self.ctrl.name != self.cfg["name"]:
            self.cfg["name"] = self.ctrl.name
            self._schedule_save()
            self._update_saved_label()
        self._update_connect_button()
        if self.scan_window is not None and self.scan_window.winfo_exists() and not self.scanning:
            self._render_scan_results()
        self._refresh_lights()

    def _update_connect_button(self) -> None:
        if self.btn_connect is None:
            return
        if self.conn_state == "connected":
            self.btn_connect.configure(text="Rozłącz", fg_color=CARD, hover_color=CARD2_HOVER, text_color=TEXT)
        elif self.conn_state in ("connecting", "reconnecting"):
            self.btn_connect.configure(text="Anuluj", fg_color=CARD, hover_color=CARD2_HOVER, text_color=TEXT)
        else:
            self.btn_connect.configure(text="Połącz", fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT)

    def _toggle_connection(self) -> None:
        if self.conn_state in ("connected", "connecting", "reconnecting"):
            self.ctrl.disconnect()
        elif self.cfg["address"]:
            self.ctrl.connect(self.cfg["address"], self.cfg["name"])
        else:
            self.open_scanner()

    def _forget_device(self) -> None:
        self.ctrl.disconnect()
        self.cfg["address"] = self.cfg["name"] = None
        self._save_now()
        self._update_saved_label()
        self._refresh_lights()

    def _update_saved_label(self) -> None:
        if self.cfg["address"]:
            self.lbl_saved.configure(text=f"{self.cfg['name'] or 'Taśma LED'}  ·  {self.cfg['address']}")
        else:
            self.lbl_saved.configure(text="Brak zapisanej taśmy")

    def _feedback(self, sent: bool) -> None:
        """Krótki komunikat, gdy polecenie dla taśmy nie poszło, bo nie ma połączenia."""
        if sent or self.conn_state == "connected":
            return
        self._toast("Taśma nie jest połączona")

    def _toast(self, text: str) -> None:
        self.lbl_toast.configure(text=f"   {text}   ", fg_color=RED)
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(3000, lambda: self.lbl_toast.configure(text="", fg_color="transparent"))

    def _log(self, msg: str) -> None:
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", f"{datetime.now():%H:%M:%S}  {msg}\n")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    # ================================================================ sterowanie
    def _strip_target(self) -> bool:
        return bool(self.cfg["targets"].get("strip", True))

    def _bulb_targets(self) -> list:
        return [self.hub.bulbs[b["id"]] for b in self.cfg["bulbs"]
                if self.cfg["targets"].get(b["id"], True) and b["id"] in self.hub.bulbs]

    def _to_strip(self, fn, *args) -> None:
        """Wysyła polecenie do taśmy, jeśli jest zaznaczona."""
        if self._strip_target():
            self._feedback(fn(*args))
        elif not self._bulb_targets():
            self._toast("Zaznacz światła u góry")

    def _apply_bulbs(self) -> None:
        """Bieżący kolor albo biel, z bieżącą jasnością, do zaznaczonych żarówek."""
        bright = int(self.cfg["brightness"])
        for bulb in self._bulb_targets():
            if self.white_k is not None:
                bulb.white(self.white_k, bright)
            else:
                bulb.colour(self.color, bright)
        self._refresh_lights()

    def _update_visuals(self) -> None:
        """Świecący podgląd w panelu górnym."""
        self.glow.show(self.color, int(self.cfg["brightness"]) / 100 if self.power_on else 0.0, resolve(CARD))

    def _ensure_on(self) -> None:
        if not self.power_on:
            self.power_on = True
            if self._strip_target():
                self.strip_on = True
                self.ctrl.power(True)
            self._update_power_ui()

    def _toggle_power(self) -> None:
        self._set_power(not self.power_on)

    def _set_power(self, on: bool) -> None:
        self.power_on = on
        if self._strip_target():
            self.strip_on = on
        self._to_strip(self.ctrl.power, on)
        for bulb in self._bulb_targets():
            bulb.power(on)
        self._update_power_ui()
        self._refresh_lights()

    def _update_power_ui(self) -> None:
        if self.power_on:
            self.btn_power.configure(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT,
                                     image=self._img_power_on)
        else:
            self.btn_power.configure(fg_color=CARD2, hover_color=CARD2_HOVER, text_color=DIM,
                                     image=self._img_power_off)
        self._update_visuals()
        if self.widget is not None:
            self.widget.refresh_power(self.power_on)

    def _on_brightness(self, value: int) -> None:
        self.cfg["brightness"] = value
        self._to_strip(self.ctrl.brightness, value)
        if self.power_on:
            self._apply_bulbs()
        self._update_visuals()
        if self.widget is not None:
            self.widget.refresh_brightness(value)
        self._schedule_save()

    def set_brightness(self, value: int, source=None) -> None:
        """Jasność ustawiona z widgetu - synchronizuje suwak w głównym oknie."""
        self._set_slider(self.sl_bright, value)
        self._on_brightness(value)

    def apply_color(self, rgb: tuple[int, int, int], from_wheel: bool = False, kelvin: int | None = None,
                    tile: str | None = None) -> None:
        rgb = tuple(int(c) for c in rgb)  # type: ignore[assignment]
        self.color = rgb
        self.white_k = kelvin
        self._update_color_ui(rgb, move_marker=not from_wheel)
        self._select_tile(tile)
        self._ensure_on()
        self._to_strip(self.ctrl.color, *rgb)
        self._apply_bulbs()
        self.cfg["color"] = list(rgb)
        self._update_visuals()
        if not from_wheel:
            self._schedule_save()

    def _update_color_ui(self, rgb: tuple[int, int, int], move_marker: bool = True) -> None:
        hx = P.rgb_to_hex(rgb)
        self.swatch.configure(fg_color=hx)
        self.ent_hex.delete(0, "end")
        self.ent_hex.insert(0, hx)
        if move_marker:
            h, s, _ = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
            self.wheel.set_hs(h, s)

    def _on_wheel(self, h: float, s: float) -> None:
        self.apply_color(P.hsv_to_rgb255(h, s), from_wheel=True)

    def _on_hex(self, _event=None) -> None:
        rgb = P.hex_to_rgb(self.ent_hex.get())
        if rgb is None:
            self._update_color_ui(self.color, move_marker=False)
        elif rgb != self.color:
            self.apply_color(rgb)

    def _on_white_tile(self, kelvin: int, name: str) -> None:
        self._set_slider(self.sl_kelvin, kelvin)
        self._on_kelvin(kelvin, tile=name)

    def _on_kelvin(self, kelvin: int, tile: str | None = None) -> None:
        self.cfg["kelvin"] = kelvin
        rgb = P.kelvin_to_rgb(kelvin)
        self.sl_kelvin.configure(button_color=P.rgb_to_hex(rgb), button_hover_color=P.rgb_to_hex(rgb))
        # Taśma RGB dostaje przybliżoną biel z RGB, żarówki - prawdziwą biel o tej temperaturze.
        self.apply_color(rgb, kelvin=kelvin, tile=tile)

    def _add_favorite(self) -> None:
        hx = P.rgb_to_hex(self.color)
        favs = [f for f in self.cfg["favorites"] if f != hx]
        favs.insert(0, hx)
        self.cfg["favorites"] = favs[:21]
        self._render_favorites()
        self._schedule_save()

    def _remove_favorite(self, idx: int) -> None:
        if 0 <= idx < len(self.cfg["favorites"]):
            del self.cfg["favorites"][idx]
            self._render_favorites()
            self._schedule_save()

    # ---------------------------------------------------------------- timer
    def _on_sleep_choice(self, value: str) -> None:
        self.cfg["sleep_minutes"] = int(value.split()[0])
        self._schedule_save()
        if self.sleep_deadline is not None:
            self.sleep_deadline = time.monotonic() + self.cfg["sleep_minutes"] * 60
        self._sleep_fired = False
        self._tick_sleep()

    def _toggle_sleep(self) -> None:
        self._sleep_fired = False
        if self.sleep_deadline is None:
            self.sleep_deadline = time.monotonic() + int(self.cfg["sleep_minutes"]) * 60
            self.btn_sleep.configure(text="Anuluj", fg_color=CARD2, hover_color=CARD2_HOVER, text_color=TEXT)
        else:
            self.sleep_deadline = None
            self.btn_sleep.configure(text="Start", fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT)
        self._tick_sleep()

    def _tick_sleep(self) -> None:
        if self.sleep_deadline is None:
            if not self._sleep_fired:
                self.lbl_sleep.configure(text=f"{int(self.cfg['sleep_minutes'])}:00", text_color=DIM)
                self.lbl_sleep_sub.configure(text="wybierz czas i kliknij Start")
            return
        left = self.sleep_deadline - time.monotonic()
        if left <= 0:
            self.sleep_deadline = None
            self._sleep_fired = True
            self.btn_sleep.configure(text="Start", fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT)
            self.lbl_sleep.configure(text="0:00", text_color=DIM)
            self.lbl_sleep_sub.configure(text="światła wyłączone przez wyłącznik czasowy")
            self._set_power(False)
            self._log("Wyłącznik czasowy: światła wyłączone")
            return
        m, s = divmod(int(left + 0.999), 60)
        self.lbl_sleep.configure(text=f"{m:d}:{s:02d}", text_color=TEXT)
        self.lbl_sleep_sub.configure(text="do wyłączenia")

    def _send_schedule(self) -> None:
        parsed = {}
        for kind, (sw, ent, checks) in self.sched_widgets.items():
            try:
                hh, mm = (int(x) for x in ent.get().strip().replace(".", ":").split(":"))
                if not (0 <= hh < 24 and 0 <= mm < 60):
                    raise ValueError
            except ValueError:
                self.lbl_sched.configure(text="Podaj godzinę jako GG:MM, np. 07:30", text_color=RED)
                return
            days = sum(bit for bit, cb in zip(P.WEEKDAY_BITS, checks) if cb.get())
            parsed[kind] = {"enabled": bool(sw.get()), "hour": hh, "minute": mm, "days": days}
        self.cfg.update(parsed)
        self._save_now()
        if self.conn_state != "connected":
            self.lbl_sched.configure(text="Zapisano lokalnie - połącz taśmę, aby wysłać", text_color=AMBER)
            return
        self.ctrl.sync_time()
        for kind, d in parsed.items():
            self.ctrl.schedule(kind == "sched_on", d["hour"], d["minute"], d["days"], d["enabled"] and d["days"] > 0)
        self.lbl_sched.configure(text="Wysłano do sterownika ✓", text_color=GREEN)
        self._log("Harmonogram wysłany do sterownika")

    # ---------------------------------------------------------------- ustawienia
    def _on_auto_connect(self) -> None:
        self.cfg["auto_connect"] = bool(self.sw_auto.get())
        self._schedule_save()

    def _on_variant(self, label: str) -> None:
        key = self.variant_labels[label]
        self.cfg["variant"] = key
        self._schedule_save()
        self.ctrl.set_variant_override(key)

    def _on_theme(self, value: str) -> None:
        self.cfg["theme"] = value
        self._schedule_save()
        ctk.set_appearance_mode(THEMES[value])
        self.after(80, self._render_theme)

    def _render_theme(self) -> None:
        """Elementy rysowane na canvas nie zmieniają koloru same - odświeżamy je przy zmianie motywu."""
        self._wheel_mode = ctk.get_appearance_mode()
        self.wheel.render(resolve(CARD))
        self._update_visuals()

    # ================================================================ różne
    def _tick(self) -> None:
        if self._closing:
            return
        if self.sleep_deadline is not None:
            self._tick_sleep()
        if ctk.get_appearance_mode() != self._wheel_mode:  # zmiana motywu systemu
            self._render_theme()
        self._refresh_lights()
        self.after(1000, self._tick)

    def _schedule_save(self) -> None:
        if self._save_job is not None:
            self.after_cancel(self._save_job)
        self._save_job = self.after(800, self._save_now)

    def _save_now(self) -> None:
        if self._save_job is not None:
            self.after_cancel(self._save_job)
            self._save_job = None
        config.save(self.cfg)

    # ================================================================ widget, zasobnik, zamykanie
    def _start_tray(self) -> None:
        try:
            self.tray = system.Tray(make_icon(64), self.app_events.put, lambda: self.widget is not None)
        except Exception as exc:
            self.tray = None
            self._log(f"Ikona w zasobniku niedostępna: {exc}")

    def _handle_app_event(self, name: str) -> None:
        if name == "show":
            self.show_main()
        elif name == "toggle_widget":
            self.toggle_widget()
        elif name == "power":
            self._toggle_power()
        elif name == "quit":
            self._quit()

    def show_main(self) -> None:
        self.deiconify()
        if self.wm_state() == "iconic":
            self.wm_state("normal")
        self.lift()
        self.focus_force()

    def show_widget(self) -> None:
        if self.widget is None or not self.widget.winfo_exists():
            self.widget = DesktopWidget(self)
            self._refresh_lights()
        self._set_widget_flag(True)

    def hide_widget(self) -> None:
        if self.widget is not None and self.widget.winfo_exists():
            self.widget.destroy()
        self.widget = None
        self._set_widget_flag(False)
        if not self.winfo_viewable():  # bez widgetu i bez okna aplikacja byłaby niewidoczna
            self.show_main()

    def toggle_widget(self) -> None:
        if self.widget is not None:
            self.hide_widget()
        else:
            self.show_widget()

    def _set_widget_flag(self, on: bool) -> None:
        if self.cfg["widget"] != on:
            self.cfg["widget"] = on
            self._schedule_save()
        if getattr(self, "sw_widget", None) is not None:
            (self.sw_widget.select if on else self.sw_widget.deselect)()
        if getattr(self, "btn_widget", None) is not None:
            self.btn_widget.configure(text=" Ukryj widget" if on else " Widget na pulpicie")
        if self.tray is not None:
            self.tray.refresh()

    def _on_widget_switch(self) -> None:
        if self.sw_widget.get():
            self.show_widget()
        else:
            self.hide_widget()

    def _on_topmost_switch(self) -> None:
        self.cfg["widget_topmost"] = bool(self.sw_topmost.get())
        self._schedule_save()
        if self.widget is not None:
            self.widget.apply_mode()

    def _on_autostart_switch(self) -> None:
        on = bool(self.sw_autostart.get())
        try:
            system.set_autostart(on)
            self._log("Autostart " + ("włączony - po zalogowaniu uruchomi się sam widget" if on else "wyłączony"))
        except OSError as exc:
            self._toast("Nie udało się zmienić autostartu")
            self._log(f"Autostart: {exc}")
            (self.sw_autostart.deselect if on else self.sw_autostart.select)()

    def _on_close(self) -> None:
        """Krzyżyk okna: przy włączonym widgecie chowa okno do zasobnika, w przeciwnym razie zamyka program."""
        if self.widget is not None and self.tray is not None:
            self.withdraw()
            if not self.cfg["tray_hint_shown"]:
                self.cfg["tray_hint_shown"] = True
                self._schedule_save()
                self.tray.notify("Aplikacja działa dalej, widget zostaje na pulpicie. "
                                 "Okno otworzysz ikoną przy zegarze.")
            return
        self._quit()

    def _quit(self) -> None:
        self._closing = True
        try:
            if self.login is not None:
                self.login.cancelled = True
            self._save_now()
            if self.widget is not None and self.widget.winfo_exists():
                self.widget.destroy()
            if self.tray is not None:
                self.tray.stop()
            self.hub.close()
            self.ctrl.close()
        finally:
            self.destroy()


def main() -> None:
    start_hidden = "--widget" in sys.argv[1:]
    if not system.acquire_single_instance():
        # już działa - pokaż jej okno zamiast uruchamiać drugą kopię
        if not system.signal_running_instance():
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, "Aplikacja ELK LED jest już uruchomiona.", "ELK LED", 0x40)
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ElkLED.Controller")
    except Exception:
        pass
    App(start_hidden=start_hidden).mainloop()
