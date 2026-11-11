"""Żarówki Wi-Fi Tuya (Setti+, Smart Life, Tuya Smart).

Klucze lokalne pobieramy jednorazowo z chmury Tuya przez logowanie kodem QR (ta sama
autoryzacja, z której korzysta Home Assistant). Potem żarówkami sterujemy bezpośrednio
w sieci lokalnej (tinytuya) - bez chmury i z małym opóźnieniem.
"""
from __future__ import annotations

import colorsys
import queue
import select
import threading
import time

CLIENT_ID = "HA_3y9q4ak7g4ephrvke"
SCHEMA = "haauthorize"
QR_PREFIX = "tuyaSmart--qrLogin?token="

# Standardowe punkty danych (DP) żarówek Tuya "v2".
DEFAULT_DPS = {
    "switch_led": 20,
    "work_mode": 21,
    "bright_value_v2": 22,
    "temp_value_v2": 23,
    "colour_data_v2": 24,
}
LIGHT_CODES = ("colour_data_v2", "colour_data", "bright_value_v2", "bright_value")
TEMP_MIN_K, TEMP_MAX_K = 2700, 6500


# ====================================================================== chmura (tylko klucze)
class TuyaLogin:
    """Logowanie kodem QR i pobranie listy żarówek z kluczami lokalnymi."""

    def __init__(self) -> None:
        from tuya_sharing import LoginControl

        self._ctl = LoginControl()
        self.user_code = ""
        self.token = ""
        self.cancelled = False

    def request_qr(self, user_code: str) -> str:
        self.user_code = user_code.strip()
        resp = self._ctl.qr_code(CLIENT_ID, SCHEMA, self.user_code)
        if not resp.get("success"):
            msg = resp.get("msg") or resp.get("code") or "nieznany błąd"
            raise RuntimeError(f"Tuya odrzuciła kod użytkownika ({msg})")
        self.token = resp["result"]["qrcode"]
        return QR_PREFIX + self.token

    def poll(self) -> dict | None:
        ok, info = self._ctl.login_result(self.token, CLIENT_ID, self.user_code)
        return info if ok else None

    def fetch_bulbs(self, info: dict) -> list[dict]:
        from tuya_sharing import Manager

        token = {k: info.get(k) for k in ("t", "uid", "expire_time", "access_token", "refresh_token")}
        manager = Manager(CLIENT_ID, self.user_code, info["terminal_id"], info["endpoint"], token, None)
        manager.update_device_cache()
        bulbs = []
        for dev in manager.device_map.values():
            codes = set(dev.status or {}) | set(dev.function or {})
            dps = {}
            for dp_id, item in (dev.local_strategy or {}).items():
                code = item.get("status_code")
                if code:
                    dps[code] = int(dp_id)
            codes |= set(dps)
            if not dev.local_key or "switch_led" not in codes or not any(c in codes for c in LIGHT_CODES):
                continue
            for code, dp_id in DEFAULT_DPS.items():
                if code in codes:
                    dps.setdefault(code, dp_id)
            bulbs.append({
                "id": dev.id,
                "name": dev.name or dev.id,
                "key": dev.local_key,
                "product": getattr(dev, "product_name", "") or "",
                "dps": dps,
                "ip": None,
                "version": None,
            })
        try:  # klucze mamy - wygaszamy sesję chmurową
            manager.unload()
        except Exception:
            pass
        bulbs.sort(key=lambda b: b["name"].lower())
        return bulbs


# ====================================================================== sterowanie lokalne
def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


class TuyaBulb:
    """Jedna żarówka: osobny wątek, trwałe połączenie TCP i kolejka "najnowsza wartość wygrywa"."""

    SEND_INTERVAL = 0.08   # maks. ~12 ramek/s na żarówkę
    STATUS_EVERY = 30.0
    HEARTBEAT_EVERY = 10.0

    def __init__(self, info: dict, hub: "BulbHub") -> None:
        self.id: str = info["id"]
        self.name: str = info.get("name") or self.id
        self.key: str = info["key"]
        self.ip: str | None = info.get("ip")
        self.version = float(info.get("version") or 3.5)
        dps = {k: int(v) for k, v in (info.get("dps") or {}).items()} or dict(DEFAULT_DPS)
        self.dp = {code: str(dps[code]) for code in dps}
        self.dp_switch = self.dp.get("switch_led", "20")
        self.dp_mode = self.dp.get("work_mode")
        self.dp_bright = self.dp.get("bright_value_v2") or self.dp.get("bright_value")
        self.dp_temp = self.dp.get("temp_value_v2") or self.dp.get("temp_value")
        self.dp_colour = self.dp.get("colour_data_v2") or self.dp.get("colour_data")
        self.hub = hub

        self.online = False
        self.attempted = False  # czy była już próba połączenia (do opisu stanu w GUI)
        self.is_on: bool | None = None
        self.mode: str | None = None
        self._pending: dict[str, object] = {}
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._reconnect = False
        self._thread = threading.Thread(target=self._run, name=f"bulb-{self.id[-4:]}", daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ API (dowolny wątek)
    def power(self, on: bool) -> None:
        self._queue({self.dp_switch: bool(on)})
        self.is_on = bool(on)

    def colour(self, rgb: tuple[int, int, int], brightness: int) -> None:
        h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
        v = v * _clamp(brightness, 0, 100) / 100
        data = "%04x%04x%04x" % (round(h * 360) % 360, round(s * 1000), round(_clamp(v * 1000, 10, 1000)))
        self.mode = "colour"
        self.is_on = True
        self._queue({self.dp_switch: True, self.dp_mode: "colour", self.dp_colour: data})

    def white(self, kelvin: int, brightness: int) -> None:
        temp = round((_clamp(kelvin, TEMP_MIN_K, TEMP_MAX_K) - TEMP_MIN_K) / (TEMP_MAX_K - TEMP_MIN_K) * 1000)
        bright = round(_clamp(brightness * 10, 10, 1000))
        self.mode = "white"
        self.is_on = True
        self._queue({self.dp_switch: True, self.dp_mode: "white", self.dp_bright: bright, self.dp_temp: temp})

    def set_address(self, ip: str, version: object = None) -> None:
        changed = ip != self.ip
        self.ip = ip
        if version:
            try:
                changed |= float(version) != self.version
                self.version = float(version)
            except (TypeError, ValueError):
                pass
        if changed or not self.online:
            self._reconnect = True
            self._wake.set()

    def probe(self, host: str) -> float | None:
        """Sprawdza, czy pod tym adresem jest ta żarówka (udane połączenie = pasujący klucz)."""
        import tinytuya

        for version in dict.fromkeys((self.version, 3.5, 3.4, 3.3)):
            dev = None
            try:
                dev = tinytuya.Device(self.id, host, self.key, version=version, connection_timeout=2,
                                      connection_retry_limit=1, connection_retry_delay=0)
                dev.set_socketRetryLimit(1)
                st = dev.status()
                if isinstance(st, dict) and isinstance(st.get("dps"), dict):
                    return version
            except Exception:
                pass
            finally:
                if dev is not None:
                    try:
                        dev.close()
                    except Exception:
                        pass
        return None

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    # ------------------------------------------------------------------ wątek
    def _queue(self, values: dict) -> None:
        with self._lock:
            for k, v in values.items():
                if k is not None:
                    self._pending[k] = v
        self._wake.set()

    def _set_state(self, online: bool, is_on: bool | None) -> None:
        if online != self.online or (is_on is not None and is_on != self.is_on):
            self.online = online
            if is_on is not None:
                self.is_on = is_on
            self.hub.events.put(("bulb_state", self.id, self.online, self.is_on))

    def _handle(self, msg) -> None:
        if isinstance(msg, dict) and isinstance(msg.get("dps"), dict):
            dps = msg["dps"]
            if self.dp_switch in dps:
                self._set_state(True, bool(dps[self.dp_switch]))
            if self.dp_mode in dps and isinstance(dps[self.dp_mode], str):
                self.mode = dps[self.dp_mode]

    def _open(self):
        import tinytuya

        try:
            dev = tinytuya.Device(self.id, self.ip, self.key, version=self.version, persist=True,
                                  connection_timeout=3, connection_retry_limit=1, connection_retry_delay=1)
            dev.set_socketTimeout(2)
            dev.set_socketRetryLimit(1)  # jedna próba połączenia - ponawiamy sami
            st = dev.status()
            dev.set_retry(False)  # potem: bez ponownych odczytów (nie blokuje na pustych potwierdzeniach)
        except Exception as exc:
            self.hub.log(f"{self.name}: {exc}")
            return None
        if not isinstance(st, dict) or "Error" in st:
            if isinstance(st, dict) and str(st.get("Err")) == "914":
                err = "zły klucz - kliknij „Pobierz klucze ponownie” w zakładce Żarówki"
            else:
                err = st.get("Error") if isinstance(st, dict) else "brak odpowiedzi"
            self.hub.log(f"{self.name} ({self.ip}): {err}")
            try:
                dev.close()
            except Exception:
                pass
            return None
        self._set_state(True, None)
        self._handle(st)
        return dev

    def _drain(self, dev) -> None:
        while True:
            sock = getattr(dev, "socket", None)
            if sock is None:
                return
            ready, _, _ = select.select([sock], [], [], 0)
            if not ready:
                return
            msg = dev.receive()
            if msg is None:
                return
            self._handle(msg)

    def _run(self) -> None:
        dev = None
        fails = 0
        last_hb = last_status = 0.0
        while not self._stop.is_set():
            if self._reconnect and dev is not None:
                try:
                    dev.close()
                except Exception:
                    pass
                dev = None
            self._reconnect = False

            if dev is None:
                if not self.ip:
                    self.hub.request_discovery()
                    self._wake.wait(5)
                    self._wake.clear()
                    continue
                dev = self._open()
                self.attempted = True
                if dev is None:
                    fails += 1
                    self._set_state(False, None)
                    if fails >= 2:
                        self.hub.request_discovery()
                    self._wake.wait(min(30, 3 * fails))
                    self._wake.clear()
                    continue
                fails = 0
                last_hb = last_status = time.monotonic()

            self._wake.wait(1.0)
            self._wake.clear()
            if self._stop.is_set() or self._reconnect:
                continue
            with self._lock:
                values, self._pending = self._pending, {}
            now = time.monotonic()
            try:
                if values:
                    r = dev.set_multiple_values(values, nowait=True)
                    if isinstance(r, dict) and r.get("Error"):
                        raise ConnectionError(r["Error"])
                    last_hb = now
                elif now - last_status > self.STATUS_EVERY:
                    r = dev.status(nowait=True)
                    if isinstance(r, dict) and r.get("Error"):
                        raise ConnectionError(r["Error"])
                    last_status = last_hb = now
                elif now - last_hb > self.HEARTBEAT_EVERY:
                    dev.heartbeat(nowait=True)
                    last_hb = now
                self._drain(dev)
            except Exception as exc:
                with self._lock:  # nie gubimy polecenia - wyślemy po ponownym połączeniu
                    self._pending = {**values, **self._pending}
                self.hub.log(f"{self.name}: utracono połączenie ({exc})")
                try:
                    dev.close()
                except Exception:
                    pass
                dev = None
                self._set_state(False, None)
                continue
            if values:
                time.sleep(self.SEND_INTERVAL)
        if dev is not None:
            try:
                dev.close()
            except Exception:
                pass


class BulbHub:
    """Wszystkie żarówki + wyszukiwanie ich adresów IP w sieci lokalnej."""

    def __init__(self) -> None:
        self.events: queue.Queue = queue.Queue()
        self.bulbs: dict[str, TuyaBulb] = {}
        self._disc_lock = threading.Lock()
        self._last_disc = 0.0

    def log(self, msg: str) -> None:
        self.events.put(("bulb_log", msg))

    def set_bulbs(self, infos: list[dict]) -> None:
        for b in self.bulbs.values():
            b.stop()
        self.bulbs = {info["id"]: TuyaBulb(info, self) for info in infos}
        if any(not info.get("ip") for info in infos):
            self.request_discovery(force=True)

    def request_discovery(self, force: bool = False) -> None:
        now = time.monotonic()
        if not self.bulbs or (not force and now - self._last_disc < 20):
            return
        if not self._disc_lock.acquire(blocking=False):
            return
        self._last_disc = now
        threading.Thread(target=self._discover, name="tuya-scan", daemon=True).start()

    def _discover(self) -> None:
        try:
            from tinytuya import scanner

            ids = list(self.bulbs)
            self.events.put(("bulb_scan", True))
            found = scanner.devices(verbose=False, scantime=10, color=False, poll=False, byID=True,
                                    assume_yes=True, wantids=ids)
            for dev_id, d in (found or {}).items():
                bulb = self.bulbs.get(dev_id)
                if bulb is not None and d.get("ip"):
                    bulb.set_address(d["ip"], d.get("version"))
                    self.events.put(("bulb_ip", dev_id, d["ip"], d.get("version")))
            missing = [i for i in ids if i in self.bulbs and i not in (found or {})]
            if missing:
                # Rozgłoszenia UDP mogła zablokować zapora - szukamy po porcie TCP 6668 i dopasowujemy kluczem.
                self._tcp_fallback(missing)
            missing = [self.bulbs[i].name for i in missing if i in self.bulbs and not self.bulbs[i].online
                       and not self.bulbs[i].ip]
            if missing:
                self.log("Nie znaleziono w sieci: " + ", ".join(missing))
        except Exception as exc:
            self.log(f"Wyszukiwanie żarówek nieudane: {exc}")
        finally:
            self.events.put(("bulb_scan", False))
            self._disc_lock.release()

    def _tcp_fallback(self, missing: list[str]) -> None:
        import ipaddress
        import socket
        from concurrent.futures import ThreadPoolExecutor

        nets = set()
        try:
            for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                addr = ipaddress.ip_address(ip)
                if addr.is_private and not addr.is_loopback and not addr.is_link_local:
                    nets.add(ipaddress.ip_network(f"{ip}/24", strict=False))
        except OSError:
            return
        busy = {b.ip for b in self.bulbs.values() if b.online and b.ip}
        hosts = [str(h) for net in nets for h in net.hosts() if str(h) not in busy]

        def probe(host: str) -> str | None:
            try:
                with socket.create_connection((host, 6668), timeout=0.5):
                    return host
            except OSError:
                return None

        with ThreadPoolExecutor(max_workers=64) as pool:
            candidates = [h for h in pool.map(probe, hosts) if h]
        for dev_id in missing:
            bulb = self.bulbs.get(dev_id)
            if bulb is None:
                continue
            for host in list(candidates):
                version = bulb.probe(host)
                if version:
                    candidates.remove(host)
                    bulb.set_address(host, version)
                    self.events.put(("bulb_ip", dev_id, host, str(version)))
                    break

    def close(self) -> None:
        for b in self.bulbs.values():
            b.stop()
