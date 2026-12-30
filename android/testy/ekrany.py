"""Przechodzi przez aplikację w emulatorze, robi zrzuty i sprawdza, co dotarło do udawanych żarówek.

    python ekrany.py APLIKACJA.apk DZIENNIK.jsonl FOLDER_ZRZUTOW

Potrzebuje emulatora z dostępem root i działającego zarowki.py na tym samym komputerze.
"""
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

APP = "io.github.sp3edqq.elkled"
apk, log, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)


def adb(*args: str, check: bool = True) -> bytes:
    return subprocess.run(["adb", *args], check=check, stdout=subprocess.PIPE, timeout=120).stdout


def sh(command: str, check: bool = True) -> str:
    return adb("shell", command, check=check).decode("utf-8", "replace")


def nodes():
    for _ in range(5):
        sh("uiautomator dump /sdcard/okno.xml", check=False)
        try:
            return list(ET.fromstring(adb("exec-out", "cat", "/sdcard/okno.xml")).iter("node"))
        except ET.ParseError:
            time.sleep(1)
    raise SystemExit("nie można odczytać ekranu")


def find(text: str, wait: float = 15):
    end = time.time() + wait
    while True:
        seen = nodes()
        for n in seen:
            if text in (n.get("text"), n.get("content-desc")):
                x1, y1, x2, y2 = map(int, re.findall(r"\d+", n.get("bounds")))
                if x2 > x1 and y2 > y1:
                    return (x1 + x2) // 2, (y1 + y2) // 2, (x1, y1, x2, y2)
        if time.time() > end:
            shot("blad")
            raise SystemExit(f"nie widać: {text}; jest: {[n.get('text') for n in seen if n.get('text')]}")


def tap(text: str):
    x, y, _ = find(text)
    sh(f"input tap {x} {y}")
    time.sleep(0.8)


def shot(name: str):
    (out / f"{name}.png").write_bytes(adb("exec-out", "screencap", "-p"))
    print("zrzut", name, flush=True)


def swipe_up():
    # przy krawędzi, bo przesunięcie po kole barw wybiera kolor
    sh(f"input swipe {W // 25} {H * 3 // 4} {W // 25} {H // 4} 400")
    time.sleep(1)


def expect(what: str, test, bulbs: int):
    """Czeka, aż ostatni stan tylu żarówek spełni warunek."""
    end = time.time() + 15
    while True:
        state: dict[str, dict] = {}
        if log.exists():
            for line in log.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                state.setdefault(row["id"], {}).update(row["dps"])
        if sum(test(s) for s in state.values()) == bulbs:
            print("żarówki:", what, flush=True)
            return
        if time.time() > end:
            shot("blad")
            raise SystemExit(f"żarówki nie dostały: {what}; stan: {state}")
        time.sleep(0.5)


adb("root", check=False)
time.sleep(2)
adb("wait-for-device")
W, H = map(int, re.findall(r"(\d+)x(\d+)", sh("wm size"))[-1])
adb("install", "-r", apk)
sh("cmd uimode night yes", check=False)
sh("settings put global sysui_demo_allowed 1; am broadcast -a com.android.systemui.demo -e command enter;"
   "am broadcast -a com.android.systemui.demo -e command notifications -e visible false", check=False)

# 1. czysta instalacja
sh(f"am start -W -n {APP}/.MainActivity")
find("Dodaj światła")
shot("1-pusta")
tap("Dodaj światła")
find("Skanuj kod z komputera")
shot("2-pusta-urzadzenia")
sh(f"am force-stop {APP}")

# 2. z żarówkami; komputer z emulatorem ma w nim adres 10.0.2.2
config = json.loads((Path(__file__).parent / "ustawienia.json").read_text(encoding="utf-8"))
ids = [b["id"] for b in config["bulbs"]]
for b in config["bulbs"]:
    b["ip"] = "10.0.2.2"
config |= {
    "strip": {"address": "AA:BB:CC:DD:EE:07", "name": "ELK-BLEDOM07", "variant": "auto"},
    "groups": [{"id": "g1", "name": "Salon", "members": ["strip", *ids[:2]]}, {"id": "g2", "name": "Biurko", "members": ids[3:]}],
    "favorites": ["#ff0050", "#00beff", "#ffaa00", "#8c00ff"], "color": "#0032ff", "brightness": 85,
}
local = out / "elkled.json"
local.write_text(json.dumps(config), encoding="utf-8")
adb("push", str(local), "/data/local/tmp/elkled.json")
files = f"/data/data/{APP}/files"
sh(f"mkdir -p {files} && cp /data/local/tmp/elkled.json {files}/ && chown -R $(stat -c %u:%g /data/data/{APP}) {files} && restorecon -R {files}")
local.unlink()
sh(f"am start -W -n {APP}/.MainActivity")
find("Salon lewa")
time.sleep(4)
shot("3-kolor")
tap("Czerwony")
expect("czerwony, jasność 85%", lambda s: s.get("21") == "colour" and s.get("24") == "000003e80352", 4)
tap("Ciepła")
expect("ciepła biel", lambda s: s.get("21") == "white" and s.get("23") == 0 and s.get("22") == 850, 4)
tap("Wyłącz światła")
expect("wyłączone", lambda s: s.get("20") is False, 4)
find("Włącz światła")
tap("Niebieski")
expect("włączone kolorem", lambda s: s.get("20") is True and s.get("21") == "colour", 4)
tap("Sypialnia")  # odznaczona nie zmienia koloru
tap("Zielony")
expect("zielony bez Sypialni", lambda s: s.get("24", "").startswith("0081"), 3)
tap("Sypialnia")
for _ in range(4):
    swipe_up()
    _, _, (x1, y1, x2, y2) = find("Koło barw")
    if abs((x2 - x1) - (y2 - y1)) < 4:  # widać całe koło
        break
sh(f"input tap {x1 + (x2 - x1) * 3 // 4} {(y1 + y2) // 2}")
expect("kolor z koła (połowa nasycenia czerwieni)", lambda s: abs(int(s["24"][4:8], 16) - 500) < 25, 4)
time.sleep(1)
shot("4-kolo")
tap("Urządzenia")
time.sleep(2)
find("włączona")
shot("5-urzadzenia")
swipe_up()
tap("Nowa grupa")
time.sleep(1)
shot("6-nowa-grupa")
tap("Anuluj")
tap("Timer")
time.sleep(1)
shot("7-timer")

# 3. szukanie taśmy i skaner kodu
tap("Urządzenia")
if "Ten telefon nie ma Bluetooth." not in {n.get("text") for n in nodes()}:
    sh("svc bluetooth enable", check=False)
    for p in ("BLUETOOTH_SCAN", "BLUETOOTH_CONNECT"):
        sh(f"pm grant {APP} android.permission.{p}")
    time.sleep(3)
    tap("Szukaj innej")
    find("Taśmy w pobliżu")
    time.sleep(2)
    shot("7a-szukanie-tasmy")
    tap("Zamknij")
    time.sleep(3)
    shot("7b-laczenie")
sh(f"pm grant {APP} android.permission.CAMERA")
tap("Skanuj kod z komputera")
find("Skieruj aparat na kod w programie ELK LED na komputerze")
time.sleep(2)
shot("7c-skaner")
sh("input keyevent BACK")
find("włączona")

# 4. jasny motyw i duży tekst
sh("cmd uimode night no", check=False)
time.sleep(2)
tap("Kolor")
shot("8-jasny")
sh("settings put system font_scale 1.3")
time.sleep(3)
shot("9-duzy-tekst")
crash = sh("logcat -d -b crash", check=False)
if APP in crash:
    raise SystemExit("aplikacja się zamknęła:\n" + crash)
print("wszystko działa")
