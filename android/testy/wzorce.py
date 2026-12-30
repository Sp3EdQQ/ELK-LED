"""Wzorce dla testów aplikacji na Androida, policzone przez wersję na Windows.

    python wzorce.py FOLDER

Dzięki nim test wykryje każdą różnicę między programami: w ramkach Bluetooth, kolorach i kodzie QR.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from PIL import Image  # noqa: E402

from elkled import phone  # noqa: E402
from elkled import protocol as P  # noqa: E402


def qr(data: str) -> Image.Image:
    import qrcode

    code = qrcode.QRCode(border=4, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_L)
    code.add_data(data)
    code.make(fit=True)
    return code.make_image().get_image().convert("L").resize((420, 420), Image.LANCZOS)  # jak w oknie programu


out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
bulbs = json.loads((HERE / "ustawienia.json").read_text(encoding="utf-8"))["bulbs"]
cfg = {
    "address": "aa:bb:cc:dd:ee:07", "name": "ELK-BLEDOM07", "favorites": ["#ff0050", "#00beff"], "bulbs": bulbs,
    "groups": [{"id": "g1", "name": "Salon", "members": ["strip", bulbs[0]["id"], bulbs[1]["id"]]}],
}
code = phone.transfer_code(cfg)
(out / "kod.raw").write_bytes(qr(code).tobytes())
data = {
    "code": code,
    "frames": {
        key: [f.hex() for f in (P.cmd_power(v, True), P.cmd_power(v, False), P.cmd_color(v, 1, 128, 255), P.cmd_brightness(v, 50))]
        for key, v in P.VARIANTS.items()
    },
    "time": P.cmd_sync_time(datetime(2026, 12, 27, 23, 5, 9)).hex(),  # niedziela
    "schedule": [P.cmd_schedule(True, 7, 30, 0b0011111, True).hex(), P.cmd_schedule(False, 23, 0, 0x7F, False).hex()],
    "kelvin": {str(k): P.rgb_to_hex(P.kelvin_to_rgb(k)) for k in range(2700, 6501, 100)},
    "hsv": [[h / 24, s / 4, P.rgb_to_hex(P.hsv_to_rgb255(h / 24, s / 4))] for h in range(24) for s in range(5)],
}
(out / "wzorce.json").write_text(json.dumps(data), encoding="utf-8")
