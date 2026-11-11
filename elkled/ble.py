"""Połączenie BLE ze sterownikiem - pętla asyncio (bleak) w osobnym wątku.

GUI woła metody tej klasy z wątku głównego; zdarzenia (stan połączenia, wyniki
skanowania, logi) wracają przez kolejkę `events`, którą GUI odczytuje cyklicznie.
"""
from __future__ import annotations

import asyncio
import queue
import threading
from collections import OrderedDict

from bleak import BleakClient, BleakScanner

from . import protocol as P

# Minimalny odstęp między ramkami - sterowniki ELK gubią komendy wysyłane szybciej.
WRITE_INTERVAL = 0.03


def _describe(exc: BaseException) -> str:
    text = str(exc).strip() or exc.__class__.__name__
    low = text.lower()
    if "turned off" in low or "no bluetooth adapters" in low or "radio" in low:
        return "Bluetooth w komputerze jest wyłączony lub niedostępny"
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return "przekroczono czas oczekiwania"
    return text


class LedController:
    def __init__(self) -> None:
        self.events: queue.Queue = queue.Queue()
        self.variant: P.Variant = P.VARIANTS["standard"]
        self.variant_override = "auto"
        self.address: str | None = None
        self.name: str | None = None
        self.connected = False

        self._lock = threading.Lock()
        self._pending: OrderedDict[str, bytes] = OrderedDict()
        self._client: BleakClient | None = None
        self._char = None
        self._write_handle: int | None = None
        self._write_response = False
        self._supervisor: asyncio.Task | None = None

        self._loop = asyncio.new_event_loop()
        self._wake = asyncio.Event()
        self._disconnected = asyncio.Event()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="ble", daemon=True)
        self._thread.start()
        self._ready.wait(5)

    # ------------------------------------------------------------------ wątek BLE
    def _run(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.create_task(self._writer())
        self._ready.set()
        self._loop.run_forever()
        # sprzątanie po close(): anulujemy zadania, żeby nie zostały "wiszące"
        pending = asyncio.all_tasks(self._loop)
        for task in pending:
            task.cancel()
        if pending:
            self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        self._loop.close()

    def _call(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    def _emit(self, *event) -> None:
        self.events.put(event)

    def _set_state(self, state: str, info: str = "") -> None:
        self._emit("state", state, info)

    # ------------------------------------------------------------------ API dla GUI
    def scan(self, timeout: float = 6.0) -> None:
        self._call(self._scan(timeout))

    def connect(self, address: str, name: str | None = None) -> None:
        self._call(self._start(address, name))

    def disconnect(self) -> None:
        self._call(self._stop())

    def close(self) -> None:
        try:
            self._call(self._stop()).result(timeout=5)
        except Exception:
            pass
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=2)

    def set_variant_override(self, key: str) -> None:
        self.variant_override = key
        if self.connected:
            self._apply_variant()
            self._emit("log", f"Wariant protokołu: {self.variant.label}")

    def send(self, key: str, data: bytes) -> bool:
        """Kolejkuje ramkę. Nowsza ramka o tym samym kluczu zastępuje starszą."""
        if not self.connected:
            return False
        with self._lock:
            self._pending.pop(key, None)
            self._pending[key] = data
        self._loop.call_soon_threadsafe(self._wake.set)
        return True

    # wygodne skróty
    def power(self, on: bool) -> bool:
        return self.send("power", P.cmd_power(self.variant, on))

    def color(self, r: int, g: int, b: int) -> bool:
        return self.send("mode", P.cmd_color(self.variant, r, g, b))

    def brightness(self, percent: int) -> bool:
        return self.send("brightness", P.cmd_brightness(self.variant, percent))

    def sync_time(self) -> bool:
        return self.send("time", P.cmd_sync_time())

    def schedule(self, turn_on: bool, hour: int, minute: int, days_mask: int, enabled: bool) -> bool:
        key = "sched_on" if turn_on else "sched_off"
        return self.send(key, P.cmd_schedule(turn_on, hour, minute, days_mask, enabled))

    # ------------------------------------------------------------------ skanowanie
    async def _scan(self, timeout: float) -> None:
        self._emit("scan_started")
        try:
            found = await BleakScanner.discover(timeout=timeout, return_adv=True)
        except Exception as exc:
            self._emit("scan_error", _describe(exc))
            return
        results = []
        for addr, (dev, adv) in found.items():
            results.append({"address": addr, "name": adv.local_name or dev.name, "rssi": adv.rssi})
        results.sort(key=lambda d: (not P.is_known_name(d["name"]), -d["rssi"]))
        self._emit("scan_done", results)

    # ------------------------------------------------------------------ połączenie
    async def _start(self, address: str, name: str | None) -> None:
        await self._stop()
        self.address, self.name = address, name
        self._supervisor = asyncio.create_task(self._supervise())

    async def _stop(self) -> None:
        task, self._supervisor = self._supervisor, None
        if task is not None:
            task.cancel()
            try:
                await task
            except BaseException:
                pass
        await self._drop_client()
        self._set_state("disconnected")

    async def _drop_client(self) -> None:
        client, self._client = self._client, None
        self._char = None
        self.connected = False
        with self._lock:
            self._pending.clear()
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass

    def _on_disconnect(self, client: BleakClient) -> None:
        if client is self._client:
            self.connected = False
            self._loop.call_soon_threadsafe(self._disconnected.set)

    async def _supervise(self) -> None:
        delay = 2.0
        while True:
            try:
                await self._connect_once()
                delay = 2.0
                await self._disconnected.wait()
                self._emit("log", "Połączenie zerwane - łączę ponownie…")
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._emit("log", f"Nie udało się połączyć: {_describe(exc)}")
            await self._drop_client()
            self._set_state("reconnecting", f"ponowna próba za {delay:.0f} s")
            await asyncio.sleep(delay)
            delay = min(delay * 1.5, 15.0)

    async def _connect_once(self) -> None:
        self._disconnected.clear()
        self._set_state("connecting", self.name or self.address or "")
        device = await BleakScanner.find_device_by_address(self.address, timeout=10.0)
        if device is None:
            raise ConnectionError(
                "sterownik nie odpowiada - sprawdź zasilanie, odległość i czy nie jest połączony z telefonem"
            )
        if device.name:
            self.name = device.name
        client = BleakClient(device, disconnected_callback=self._on_disconnect, timeout=15.0)
        await client.connect()
        self._client = client

        char = None
        for uuid in P.WRITE_UUIDS:
            char = client.services.get_characteristic(uuid)
            if char is not None:
                break
        if char is None:
            raise ConnectionError("brak charakterystyki FFF3 - to urządzenie nie jest sterownikiem ELK")
        self._char = char
        self._write_handle = char.handle
        self._write_response = "write-without-response" not in char.properties
        self._apply_variant()
        self.connected = True
        self._set_state("connected", self.name or self.address or "")
        self._emit("log", f"Połączono z {self.name} ({self.address}), wariant: {self.variant.label}")
        # Synchronizacja zegara - potrzebna dla harmonogramu w sterowniku.
        await self._write(P.cmd_sync_time())

    def _apply_variant(self) -> None:
        key = self.variant_override
        if key not in P.VARIANTS:
            key = P.detect_variant(self.name, self._write_handle)
        self.variant = P.VARIANTS[key]

    # ------------------------------------------------------------------ zapis
    async def _writer(self) -> None:
        while True:
            await self._wake.wait()
            self._wake.clear()
            while True:
                with self._lock:
                    if not self._pending:
                        break
                    _, data = self._pending.popitem(last=False)
                await self._write(data)
                await asyncio.sleep(WRITE_INTERVAL)

    async def _write(self, data: bytes) -> None:
        client, char = self._client, self._char
        if client is None or char is None or not client.is_connected:
            return
        try:
            await client.write_gatt_char(char, data, response=self._write_response)
        except Exception as exc:
            self._emit("log", f"Błąd wysyłania: {_describe(exc)}")
