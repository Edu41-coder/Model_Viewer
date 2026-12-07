"""Evalúa JavaScript en una página con Chrome sin ventana, en tiempo real (etapa 12).

`--dump-dom --virtual-time-budget` congela el reloj (performance.now no avanza mientras se
ejecuta JS), así que no sirve para medir rendimiento. Este cliente mínimo del protocolo
DevTools (solo biblioteca estándar) abre la página, espera a que una expresión sea verdadera
y devuelve el valor de otra.

    .venv/bin/python tests/cdp_eval.py URL --until "EXPR" --value "EXPR" [--timeout 600]

Ejemplo (prueba de rendimiento):
    .venv/bin/python tests/cdp_eval.py http://localhost/Model_Viewer/web/tests/perf.html \\
        --until "document.getElementById('out').textContent.startsWith('RENDIMIENTO')" \\
        --value "document.getElementById('out').textContent"
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request


class WebSocket:
    def __init__(self, url: str):
        assert url.startswith("ws://")
        hostport, path = url[5:].split("/", 1)
        host, port = hostport.split(":")
        self.sock = socket.create_connection((host, int(port)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                           "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += self.sock.recv(4096)
        if b" 101 " not in resp.split(b"\r\n", 1)[0]:
            raise RuntimeError(resp[:200])
        self.buf = resp.split(b"\r\n\r\n", 1)[1]
        self.next_id = 0

    def _recv_exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("conexión cerrada")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, text: str) -> None:
        data = text.encode()
        head = bytes([0x81])
        n = len(data)
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self) -> str:
        parts = []
        while True:
            b0, b1 = self._recv_exact(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._recv_exact(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._recv_exact(8))[0]
            payload = self._recv_exact(n)
            if b0 & 0x0F in (0x1, 0x0):
                parts.append(payload)
                if b0 & 0x80:
                    return b"".join(parts).decode()

    def call(self, method: str, **params):
        self.next_id += 1
        mid = self.next_id
        self.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]


def evaluate(ws: WebSocket, expr: str):
    r = ws.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
    if "exceptionDetails" in r:
        return None
    return r["result"].get("value")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--until", required=True)
    ap.add_argument("--value", required=True)
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--screenshot", help="PNG file: capture the page after evaluating --value")
    a = ap.parse_args(argv)
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    prof = tempfile.mkdtemp(prefix="cdp_")
    proc = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
                             f"--user-data-dir={prof}", f"--remote-debugging-port={a.port}",
                             "--window-size=1500,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/json"))
                page = next(p for p in pages if p.get("type") == "page")
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("Chrome no responde")
        ws = WebSocket(page["webSocketDebuggerUrl"])
        ws.call("Page.enable")
        ws.call("Page.navigate", url=a.url)
        t0 = time.time()
        while time.time() - t0 < a.timeout:
            if evaluate(ws, f"Boolean({a.until})"):
                print(evaluate(ws, a.value))
                if a.screenshot:
                    time.sleep(0.5)
                    png = ws.call("Page.captureScreenshot", format="png")["data"]
                    with open(a.screenshot, "wb") as f:
                        f.write(base64.b64decode(png))
                return 0
            time.sleep(1)
        print("TIEMPO AGOTADO:", evaluate(ws, a.value))
        return 1
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(prof, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
