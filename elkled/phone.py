"""Przeniesienie taśmy, żarówek i grup do aplikacji na Androida jednym kodem QR."""
from __future__ import annotations

import base64
import json
import zlib

from .tuya import DEFAULT_DPS

PREFIX = "ELKLED1:"
MAX_LENGTH = 2300  # dłuższego kodu aparat nie odczyta z ekranu


def transfer_code(cfg: dict, strip_variant: str = "auto") -> str:
    """Treść kodu QR. Zawiera klucze żarówek - kto go zeskanuje, może nimi sterować w tej samej sieci."""
    data: dict = {"bulbs": [], "groups": cfg["groups"], "favorites": cfg["favorites"][:12]}
    if cfg["address"]:
        data["strip"] = {"address": cfg["address"].upper(), "name": cfg["name"] or "Taśma LED", "variant": strip_variant}
    for b in cfg["bulbs"]:
        bulb = {k: b[k] for k in ("id", "name", "key")}
        if b.get("ip"):
            bulb["ip"] = b["ip"]
        if b.get("version"):
            bulb["version"] = str(b["version"])
        if b.get("dps") and b["dps"] != DEFAULT_DPS:
            bulb["dps"] = b["dps"]
        data["bulbs"].append(bulb)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return PREFIX + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode("ascii")
