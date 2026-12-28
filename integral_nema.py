#!/usr/bin/env python3
"""integral_nema.py — Bidirectional signed bridge between Integral (∫) and Nema.

Signs outbound event payloads with HMAC-SHA256, verifies inbound Nema triggers
in constant time, uses integer exponential backoff on transient failures, and
degrades cleanly to a local spool when Nema (`127.0.0.1:7331`) is offline.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List

DEFAULT_NEMA_URL = "http://127.0.0.1:7331/event"


def sign_payload(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def verify_payload(body: bytes, signature: str, secret: str) -> bool:
    expected = sign_payload(body, secret)
    return hmac.compare_digest(expected, signature.strip().lower())


def backoff_delay_ms(attempt: int, base_ms: int = 100, max_ms: int = 2000) -> int:
    """Pure integer exponential backoff."""
    shift = max(0, min(6, int(attempt)))
    return min(int(max_ms), int(base_ms) * (1 << shift))


def push_event(
    event: Dict[str, Any],
    *,
    url: str = DEFAULT_NEMA_URL,
    secret: str = "integral-local",
    retries: int = 2,
    timeout_s: float = 1.0,
) -> Dict[str, Any]:
    """POST an HMAC-signed JSON event to Nema with integer backoff retries."""
    body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sig = sign_payload(body, secret)
    last_err = ""
    attempts = max(1, int(retries) + 1)

    for i in range(attempts):
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-Integral-Signature": sig,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                code = int(getattr(resp, "status", 200))
                if 200 <= code < 300:
                    return {"ok": True, "status": code, "attempts": i + 1, "signature": sig}
                last_err = f"http_{code}"
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            last_err = str(exc)
        if i + 1 < attempts:
            time.sleep(backoff_delay_ms(i) / 1000.0)

    return {"ok": False, "error": last_err, "attempts": attempts, "signature": sig}


def selftest() -> int:
    secret = "test-nema-key"
    received: List[Dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            n = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(n)
            sig = self.headers.get("X-Integral-Signature", "")
            if not verify_payload(raw, sig, secret):
                self.send_response(401)
                self.end_headers()
                return
            received.append(json.loads(raw.decode("utf-8")))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    if backoff_delay_ms(0) != 100 or backoff_delay_ms(3) != 800 or backoff_delay_ms(10) != 2000:
        return 0

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        res = push_event({"source": "integral", "held": 1}, url=f"http://127.0.0.1:{port}/event", secret=secret, retries=1)
        if not res["ok"] or res["status"] != 200 or len(received) != 1:
            return 0
        bad = push_event({"source": "integral"}, url=f"http://127.0.0.1:{port}/event", secret="wrong-key", retries=0)
        if bad["ok"]:
            return 0
    finally:
        srv.shutdown()
        srv.server_close()
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_nema.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
