"""Ustawienia aplikacji zapisywane w %APPDATA%\\ElkLED\\config.json."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

APP_DIR = Path(os.environ.get("APPDATA") or Path.home()) / "ElkLED"
CONFIG_FILE = APP_DIR / "config.json"

DEFAULTS: dict = {
    "address": None,
    "name": None,
    "auto_connect": True,
    "show_all_devices": False,
    "variant": "auto",
    "theme": "Ciemny",
    "tab": "Kolor",
    "color": [255, 0, 120],
    "brightness": 100,
    "kelvin": 4000,
    "favorites": [],
    "sleep_minutes": 30,
    "sched_on": {"enabled": False, "hour": 7, "minute": 0, "days": 0x7F},
    "sched_off": {"enabled": False, "hour": 23, "minute": 0, "days": 0x7F},
    # żarówki Wi-Fi Tuya: [{id, name, key, dps, ip, version}]
    "bulbs": [],
    # które światła reagują na wspólne sterowanie: {"strip": bool, "<id żarówki>": bool}
    "targets": {"strip": True},
    # grupy świateł: [{"id": str, "name": str, "members": ["strip", "<id żarówki>", ...]}]
    "groups": [],
    # widget na pulpicie
    "widget": False,
    "widget_pos": None,
    "widget_topmost": False,
    "tray_hint_shown": False,
    "tuya_user_code": "",
}


def load() -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    return cfg


def save(cfg: dict) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, CONFIG_FILE)
    except OSError:
        pass
