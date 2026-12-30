"""Udawane żarówki Tuya 3.3, 3.4 i 3.5 do testów (ramki pakuje i sprawdza biblioteka tinytuya).

    python zarowki.py USTAWIENIA.json DZIENNIK.jsonl [ADRES ...]

USTAWIENIA.json ma klucz "bulbs" jak ustawienia aplikacji. Pod jednym adresem może działać wiele żarówek:
rozpoznajemy je po kluczu. Każda zmiana trafia do dziennika jako jeden wiersz JSON.
"""
import hmac
import json
import os
import socketserver
import struct
import sys
import threading
from hashlib import sha256

import tinytuya
from tinytuya.core import header as H
from tinytuya.core.crypto_helper import AESCipher
from tinytuya.core.message_helper import TuyaMessage, pack_message, parse_header, unpack_message

lock = threading.Lock()


class Bulb:
    def __init__(self, info):
        self.id, self.key, self.version = info["id"], info["key"].encode("latin1"), info["version"]
        self.dps = {"20": True, "21": "colour", "22": 1000, "23": 500, "24": "00dc03e803e8"}


class Handler(socketserver.BaseRequestHandler):
    def recv(self, n):
        data = b""
        while len(data) < n:
            part = self.request.recv(n - len(data))
            if not part:
                raise ConnectionError
            data += part
        return data

    def frame(self):
        prefix = self.recv(4)
        head = prefix + self.recv(14 if prefix == H.PREFIX_6699_BIN else 12)
        info = parse_header(head)
        return head + self.recv(info.total_length - len(head)), info

    def handle(self):
        bulb = session = None
        self.seq = 0
        try:
            while True:
                data, info = self.frame()
                modern = info.prefix == H.PREFIX_6699_VALUE
                if bulb is None:
                    bulb, version = self.identify(data, info, modern)
                    if bulb is None:
                        return  # zły klucz: prawdziwa żarówka też się rozłącza
                    session = bulb.key
                msg = unpack_message(data, hmac_key=session if version != "3.3" else None, header=info, no_retcode=True)
                assert msg.crc_good, "zła suma kontrolna"
                body = msg.payload
                if version == "3.4":
                    body = AESCipher(session).decrypt(body, False, decode_text=False, verify_padding=True)
                if msg.cmd == tinytuya.SESS_KEY_NEG_START:
                    theirs, mine = body, os.urandom(16)
                    self.reply(version, session, tinytuya.SESS_KEY_NEG_RESP, mine + hmac.new(bulb.key, theirs, sha256).digest())
                    continue
                if msg.cmd == tinytuya.SESS_KEY_NEG_FINISH:
                    assert body == hmac.new(bulb.key, mine, sha256).digest(), "zły podpis klucza sesji"
                    mixed = bytes(a ^ b for a, b in zip(theirs, mine))
                    cipher = AESCipher(bulb.key)
                    session = (cipher.encrypt(mixed, False, pad=False) if version == "3.4"
                               else cipher.encrypt(mixed, use_base64=False, pad=False, iv=theirs[:12])[12:28])
                    continue
                if body.startswith(version.encode()):
                    body = body[15:]
                if version == "3.3":
                    body = AESCipher(session).decrypt(body, False, decode_text=False, verify_padding=True)
                self.command(bulb, version, session, msg.cmd, json.loads(body))
        except (ConnectionError, OSError):
            pass

    def identify(self, data, info, modern):
        for bulb in self.server.bulbs:
            version = "3.5" if modern else "3.4" if info.cmd == tinytuya.SESS_KEY_NEG_START else "3.3"
            if bulb.version != version:
                continue
            try:
                msg = unpack_message(data, hmac_key=bulb.key if version != "3.3" else None, header=info, no_retcode=True)
                if version == "3.3":
                    AESCipher(bulb.key).decrypt(msg.payload, False, decode_text=False, verify_padding=True)
                if msg.crc_good:
                    return bulb, version
            except Exception:
                pass
        return None, None

    def command(self, bulb, version, session, cmd, body):
        if cmd == tinytuya.HEART_BEAT:
            return self.reply(version, session, cmd, b"")
        dps = body.get("dps") or body.get("data", {}).get("dps")
        if dps and cmd in (tinytuya.CONTROL, tinytuya.CONTROL_NEW):
            assert cmd == (tinytuya.CONTROL if version == "3.3" else tinytuya.CONTROL_NEW)
            bulb.dps.update(dps)
            with lock, open(self.server.log, "a", encoding="utf-8") as f:
                f.write(json.dumps({"id": bulb.id, "version": version, "dps": dps}) + "\n")
            self.reply(version, session, cmd, b"")
            state = {"dps": dps} if version == "3.3" else {"protocol": 4, "t": 1, "data": {"dps": dps}}
            return self.reply(version, session, tinytuya.STATUS, json.dumps(state).encode(), header=True)
        self.reply(version, session, cmd, json.dumps({"dps": bulb.dps}).encode())

    def reply(self, version, session, cmd, body, header=False):
        self.seq += 1
        head = version.encode() + 12 * b"\0" if header else b""
        if version == "3.5":
            out = pack_message(TuyaMessage(self.seq, cmd, 0, head + body, 0, True, H.PREFIX_6699_VALUE, True), session)
        else:
            if version == "3.4":
                body = AESCipher(session).encrypt(head + body, False)
            elif body:
                body = head + AESCipher(session).encrypt(body, False)
            payload = struct.pack(">I", 0) + body
            out = pack_message(TuyaMessage(self.seq, cmd, 0, payload, 0, True, H.PREFIX_55AA_VALUE, False),
                               session if version == "3.4" else None)
        self.request.sendall(out)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        bulbs = [Bulb(b) for b in json.load(f)["bulbs"]]
    for address in sys.argv[3:] or ["127.0.0.1"]:
        server = Server((address, 6668), Handler)
        server.bulbs, server.log = bulbs, sys.argv[2]
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print("żarówki gotowe", flush=True)
    threading.Event().wait()
