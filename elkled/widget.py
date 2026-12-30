"""Widget na pulpit: włącznik, jasność, wybór grupy, szybkie kolory i stan świateł.

Okno bez ramki. W trybie "na pulpicie" jego właścicielem jest okno pulpitu (Progman), więc leży
pod zwykłymi oknami i zostaje widoczne po Win+D - jak gadżet. Opcjonalnie "zawsze na wierzchu".
"""
from __future__ import annotations

import ctypes
import tkinter as tk
from typing import TYPE_CHECKING

import customtkinter as ctk

from . import protocol as P
from .graphics import icon_image, make_icon
from .theme import (ACCENT, ACCENT_HOVER, CARD, CARD2, CARD2_HOVER, DIM, G_CLOSE, G_OPEN, G_POWER, G_SUN, GREY,
                    ON_ACCENT, PALETTE, TEXT, WHITES, mix, to_hex)

if TYPE_CHECKING:
    from .gui import App

_user32 = ctypes.windll.user32
_user32.GetAncestor.restype = ctypes.c_void_p
_user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
_user32.FindWindowW.restype = ctypes.c_void_p
_user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
_user32.SetWindowLongPtrW.restype = ctypes.c_void_p
_user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
_user32.GetWindowLongPtrW.restype = ctypes.c_void_p
_user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
_user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_int, ctypes.c_uint]
_user32.GetSystemMetrics.argtypes = [ctypes.c_int]

GWLP_HWNDPARENT = -8
HWND_BOTTOM = 1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010


class DesktopWidget(ctk.CTkToplevel):
    # bez paska tytułu - customtkinter nie musi go przemalowywać (unikamy mrugania okna)
    _deactivate_windows_window_header_manipulation = True

    def __init__(self, app: "App") -> None:
        super().__init__(app, fg_color=CARD)
        self.app = app
        self.title("ELK LED - widget")
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-alpha", 0.96)
        self._drag: tuple[int, int] | None = None
        self._last_status = None
        self._group_labels: dict[str, str | None] = {}
        self.color_buttons: dict[str, ctk.CTkButton] = {}
        self.sel_tile: str | None = None
        self.f_small = ctk.CTkFont("Segoe UI", 11)
        self.f_norm = ctk.CTkFont("Segoe UI", 12)
        self.f_bold = ctk.CTkFont("Segoe UI", 13, "bold")
        self._build()
        self.refresh_all()
        self.update_idletasks()
        self._place()
        self.deiconify()
        self.after(80, self.apply_mode)
        self.bind("<FocusOut>", lambda e: self.after(400, self._push_down))

    # ---------------------------------------------------------------- budowa
    def _glyph(self, glyph: str, color, size: int = 16):
        light_c, dark_c = (color, color) if isinstance(color, str) else color
        light, dark = icon_image(glyph, light_c), icon_image(glyph, dark_c)
        if light is None or dark is None:
            return None
        return ctk.CTkImage(light_image=light, dark_image=dark, size=(size, size))

    def _icon_button(self, master, glyph: str, fallback: str, command) -> ctk.CTkButton:
        img = self._glyph(glyph, DIM, 14)
        b = ctk.CTkButton(master, text="" if img else fallback, image=img, width=28, height=28, corner_radius=8,
                          fg_color="transparent", hover_color=CARD2_HOVER, text_color=DIM, command=command)
        b.pack(side="right", padx=(2, 0))
        return b

    def _build(self) -> None:
        body = ctk.CTkFrame(self, fg_color=CARD, corner_radius=0)
        body.pack(fill="both", expand=True)

        head = ctk.CTkFrame(body, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(10, 4))
        self._logo = ctk.CTkImage(make_icon(64), size=(20, 20))
        logo = ctk.CTkLabel(head, text="", image=self._logo, width=20)
        logo.pack(side="left")
        title = ctk.CTkLabel(head, text="ELK LED", font=self.f_bold, text_color=TEXT)
        title.pack(side="left", padx=(6, 0))
        self._icon_button(head, G_CLOSE, "✕", self.app.hide_widget)
        self._icon_button(head, G_OPEN, "⤢", self.app.show_main)
        self._img_on = self._glyph(G_POWER, ON_ACCENT, 15)
        self._img_off = self._glyph(G_POWER, DIM, 15)
        self.btn_power = ctk.CTkButton(head, text="" if self._img_on else "⏻", image=self._img_on, width=34, height=28,
                                       corner_radius=10, command=self.app._toggle_power)
        self.btn_power.pack(side="right", padx=(0, 4))
        for w in (head, logo, title):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)
            w.bind("<ButtonRelease-1>", self._end_drag)

        self.opt_group = ctk.CTkOptionMenu(body, values=["Wszystkie"], command=self._on_group, height=30,
                                           corner_radius=10, font=self.f_norm, dropdown_font=self.f_norm,
                                           fg_color=CARD2, button_color=CARD2, button_hover_color=CARD2_HOVER,
                                           text_color=TEXT)
        self.opt_group.pack(fill="x", padx=12, pady=(4, 6))

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", padx=12)
        sun = self._glyph(G_SUN, DIM, 15)
        ctk.CTkLabel(row, text="" if sun else "☀", image=sun, width=18, text_color=DIM).pack(side="left")
        self.sl_bright = ctk.CTkSlider(row, from_=0, to=100, number_of_steps=100, height=16, width=190,
                                       command=self._on_bright, progress_color=ACCENT, button_color=ACCENT,
                                       button_hover_color=ACCENT_HOVER, fg_color=CARD2)
        self.sl_bright.pack(side="left", fill="x", expand=True, padx=6)
        self.lbl_bright = ctk.CTkLabel(row, text="", font=self.f_small, text_color=DIM, width=34)
        self.lbl_bright.pack(side="right")

        pal = ctk.CTkFrame(body, fg_color="transparent")
        pal.pack(padx=10, pady=(8, 2))
        swatches = [(n, rgb, None) for n, rgb in PALETTE] + [(n, P.kelvin_to_rgb(k), k) for n, k in WHITES]
        for i, (name, rgb, kelvin) in enumerate(swatches):
            hx = to_hex(rgb)
            b = ctk.CTkButton(pal, text="", width=32, height=32, corner_radius=16, fg_color=hx,
                              hover_color=to_hex(mix(rgb, (255, 255, 255), 0.25)), border_width=2,
                              border_color=CARD2, command=lambda c=rgb, n=name, k=kelvin: self._on_color(c, n, k))
            b.grid(row=i // 6, column=i % 6, padx=3, pady=3)
            self.color_buttons[name] = b

        status = ctk.CTkFrame(body, fg_color="transparent")
        status.pack(fill="x", padx=14, pady=(6, 10))
        self.dot_strip = ctk.CTkLabel(status, text="●", font=self.f_small, text_color=GREY, width=8)
        self.dot_strip.pack(side="left")
        self.lbl_strip = ctk.CTkLabel(status, text="Taśma", font=self.f_small, text_color=DIM)
        self.lbl_strip.pack(side="left", padx=(4, 12))
        self.dot_bulbs = ctk.CTkLabel(status, text="●", font=self.f_small, text_color=GREY, width=8)
        self.dot_bulbs.pack(side="left")
        self.lbl_bulbs = ctk.CTkLabel(status, text="Żarówki", font=self.f_small, text_color=DIM)
        self.lbl_bulbs.pack(side="left", padx=(4, 0))

    # ---------------------------------------------------------------- akcje
    def _on_group(self, label: str) -> None:
        group_id = self._group_labels.get(label, "__keep")
        if group_id is None:
            self.app._select_all_lights()
        elif group_id != "__keep":
            self.app._select_group(group_id)
        self.refresh_selection()

    def _on_bright(self, value: float) -> None:
        self.app.set_brightness(int(round(value)), source=self)

    def _on_color(self, rgb, name: str, kelvin: int | None) -> None:
        if kelvin is not None:
            self.app._on_white_tile(kelvin, name)
        else:
            self.app.apply_color(rgb, tile=name)

    # ---------------------------------------------------------------- odświeżanie (woła aplikacja)
    def refresh_all(self) -> None:
        self.refresh_power(self.app.power_on)
        self.refresh_brightness(int(self.app.cfg["brightness"]))
        self.refresh_selection()
        self.refresh_tile(self.app.sel_tile)

    def refresh_power(self, on: bool) -> None:
        if on:
            self.btn_power.configure(fg_color=ACCENT, hover_color=ACCENT_HOVER, image=self._img_on)
        else:
            self.btn_power.configure(fg_color=CARD2, hover_color=CARD2_HOVER, image=self._img_off)

    def refresh_brightness(self, value: int) -> None:
        self.sl_bright.set(value)
        self.lbl_bright.configure(text=f"{value}%")

    def refresh_selection(self) -> None:
        labels: dict[str, str | None] = {"Wszystkie": None}
        for group in self.app.cfg["groups"]:
            name = group["name"]
            while name in labels:
                name += " "
            labels[name] = group["id"]
        self._group_labels = labels
        selected = self.app._selected_lights()
        current = "Własny wybór"
        if len(selected) == len(self.app._lights()):
            current = "Wszystkie"
        else:
            for label, gid in labels.items():
                group = next((g for g in self.app.cfg["groups"] if g["id"] == gid), None)
                if group is not None and self.app._group_members(group) == selected and selected:
                    current = label
                    break
        values = list(labels)
        if self.opt_group.cget("values") != values:
            self.opt_group.configure(values=values)
        if self.opt_group.get() != current:
            self.opt_group.set(current)

    def refresh_tile(self, name: str | None) -> None:
        if name == self.sel_tile:
            return
        if self.sel_tile in self.color_buttons:
            self.color_buttons[self.sel_tile].configure(border_color=CARD2)
        self.sel_tile = name
        if name in self.color_buttons:
            self.color_buttons[name].configure(border_color=TEXT)

    def refresh_status(self, strip: tuple[str, str], bulbs: tuple[str, str], has_bulbs: bool) -> None:
        state = (strip, bulbs, has_bulbs)
        if state == self._last_status:
            return
        self._last_status = state
        self.dot_strip.configure(text_color=strip[0])
        self.lbl_strip.configure(text=f"Taśma: {strip[1]}")
        self.dot_bulbs.configure(text_color=bulbs[0])
        self.lbl_bulbs.configure(text=f"Żarówki: {bulbs[1]}" if has_bulbs else "Żarówki: brak")

    # ---------------------------------------------------------------- okno: tryb, pozycja, przeciąganie
    def _hwnd(self) -> int:
        return _user32.GetAncestor(self.winfo_id(), 2) or self.winfo_id()  # GA_ROOT

    def apply_mode(self) -> None:
        """Na pulpicie (właściciel = pulpit, na spodzie) albo zawsze na wierzchu."""
        try:
            hwnd = self._hwnd()
            try:  # zaokrąglone rogi w Windows 11
                pref = ctypes.c_int(2)  # DWMWCP_ROUND
                ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 33, ctypes.byref(pref), 4)
            except Exception:
                pass
            if self.app.cfg["widget_topmost"]:
                _user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, None)
                self.attributes("-topmost", True)
            else:
                self.attributes("-topmost", False)
                desktop = _user32.FindWindowW("Progman", None)
                if desktop:
                    _user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, desktop)
                self._push_down()
        except Exception as exc:
            self.app._log(f"Widget: {exc}")

    def owner(self) -> int | None:
        return _user32.GetWindowLongPtrW(self._hwnd(), GWLP_HWNDPARENT)

    def _push_down(self) -> None:
        if self.app.cfg["widget_topmost"] or self._drag is not None or not self.winfo_exists():
            return
        try:
            _user32.SetWindowPos(self._hwnd(), HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        except Exception:
            pass

    def _place(self) -> None:
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        vx, vy = _user32.GetSystemMetrics(76), _user32.GetSystemMetrics(77)  # wirtualny ekran (wszystkie monitory)
        vw, vh = _user32.GetSystemMetrics(78), _user32.GetSystemMetrics(79)
        pos = self.app.cfg.get("widget_pos")
        if pos and vx <= pos[0] <= vx + vw - 60 and vy <= pos[1] <= vy + vh - 60:
            x, y = int(pos[0]), int(pos[1])
        else:  # domyślnie: prawy górny róg głównego monitora
            x, y = self.winfo_screenwidth() - w - 40, 60
        tk.Toplevel.wm_geometry(self, f"+{x}+{y}")

    def _start_drag(self, e) -> None:
        self._drag = (e.x_root - self.winfo_x(), e.y_root - self.winfo_y())

    def _do_drag(self, e) -> None:
        if self._drag is not None:
            tk.Toplevel.wm_geometry(self, f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _end_drag(self, _e) -> None:
        self._drag = None
        self.app.cfg["widget_pos"] = [self.winfo_x(), self.winfo_y()]
        self.app._schedule_save()
        self.after(300, self._push_down)
