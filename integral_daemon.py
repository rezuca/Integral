#!/usr/bin/env python3
"""integral_daemon.py — Lightweight HMAC-verified HTTP daemon for Integral (∫).

Runs on Termux, Linux, macOS, or Raspberry Pi with zero external dependencies:
  - GET  /health   -> liveness probe
  - GET  /status   -> read-only evolution & skill registry snapshot
  - POST /trigger  -> constant-time HMAC-SHA256 verified trigger dispatched via
                      `integral_eco_hook.handle_trigger()` (`pulse`, `swarm`,
                      `estop-all`, `report`, `discover`)

Binds strictly to `127.0.0.1` by default (never exposes an unauthenticated
network listener).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

import integral_eco_hook
import integral_evolve_report
import integral_grow
import integral_nema
import integral_rsi

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 7341
MAX_BODY_BYTES = 16384


def make_handler(
    *,
    secret: str,
    grow: Optional[integral_grow.GrowEngine] = None,
    rsi: Optional[integral_rsi.RSIEngine] = None,
    log_path: Optional[str] = None,
    root: Optional[str] = None,
):
    """Build a request handler bound to a specific secret and optional state paths."""

    class IntegralDaemonHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, obj: Dict[str, Any]) -> None:
            raw = json.dumps(obj, sort_keys=True).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send_json(200, {"ok": True, "service": "integral", "mode": "daemon"})
                return
            if self.path == "/status":
                rep = integral_evolve_report.build_report(grow=grow, rsi=rsi, pulse_log=log_path)
                self._send_json(200, rep)
                return
            self._send_json(404, {"ok": False, "error": "not_found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/trigger":
                self._send_json(404, {"ok": False, "error": "not_found"})
                return
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send_json(400, {"ok": False, "error": "invalid_content_length"})
                return
            body = self.rfile.read(length)
            sig = self.headers.get("X-Integral-Signature", "")
            if not sig or not integral_nema.verify_payload(body, sig, secret):
                self._send_json(401, {"ok": False, "error": "invalid_signature"})
                return
            try:
                event = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"ok": False, "error": "invalid_json"})
                return
            res = integral_eco_hook.handle_trigger(event, grow=grow, rsi=rsi, log_path=log_path, root=root)
            self._send_json(200 if res.get("ok") else 400, res)

    return IntegralDaemonHandler


def serve(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    secret: Optional[str] = None,
) -> None:
    sec = secret or os.environ.get("INTEGRAL_NEMA_SECRET", "integral-local")
    srv = ThreadingHTTPServer((host, int(port)), make_handler(secret=sec))
    print(json.dumps({"ok": True, "listening": f"http://{host}:{port}", "auth": "hmac-sha256"}, sort_keys=True), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def _http_get(url: str) -> tuple[int, Dict[str, Any]]:
    with urllib.request.urlopen(url, timeout=3) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def _http_post(url: str, body: bytes, sig: str = "") -> tuple[int, Dict[str, Any]]:
    headers = {"Content-Type": "application/json"}
    if sig:
        headers["X-Integral-Signature"] = sig
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def selftest() -> int:
    secret = "test-secret-key"
    with tempfile.TemporaryDirectory(prefix="integral_daemon_test_") as td:
        grow = integral_grow.GrowEngine(root=os.path.join(td, "skills"))
        grow.seed_defaults()
        rsi = integral_rsi.RSIEngine(grow=grow, root=os.path.join(td, "rsi"))
        lp = os.path.join(td, "pulse.jsonl")

        srv = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(secret=secret, grow=grow, rsi=rsi, log_path=lp, root=td),
        )
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            code, h = _http_get(f"{base}/health")
            if code != 200 or not h.get("ok"):
                return 0

            code, st = _http_get(f"{base}/status")
            if code != 200 or not st.get("ok") or len(st.get("skills", [])) != 2:
                return 0

            payload = json.dumps({"action": "report"}, sort_keys=True, separators=(",", ":")).encode("utf-8")
            # Unsigned rejected
            c_un, _ = _http_post(f"{base}/trigger", payload, sig="")
            if c_un != 401:
                return 0
            # Bad signature rejected
            c_bad, _ = _http_post(f"{base}/trigger", payload, sig="deadbeef")
            if c_bad != 401:
                return 0
            # Valid HMAC signature accepted
            good_sig = integral_nema.sign_payload(payload, secret)
            c_ok, out = _http_post(f"{base}/trigger", payload, sig=good_sig)
            if c_ok != 200 or not out.get("ok") or out.get("action") != "report":
                return 0
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(timeout=2)
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    host = DEFAULT_HOST
    port = DEFAULT_PORT
    for i, tok in enumerate(argv[1:], start=1):
        if tok == "--host" and i + 1 < len(argv):
            host = argv[i + 1]
        elif tok == "--port" and i + 1 < len(argv):
            port = int(argv[i + 1])
    serve(host=host, port=port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
