#!/usr/bin/env python3
"""integral_server.py — Zero-dependency local HTTP server for Integral Intelligence (∫).

Serves integral_console.html and exposes live JSON endpoints bound to 127.0.0.1
(optional INTEGRAL_TOKEN bearer auth, mirroring Nema) plus HMAC-SHA256 webhooks
at POST /webhook/<source>.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict

import integral
import integral_confirm
import integral_loop
import integral_organs
import integral_webhook

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONSOLE_HTML = os.path.join(BASE_DIR, "integral_console.html")
DEFAULT_HOST = os.environ.get("INTEGRAL_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("INTEGRAL_PORT", "7340"))


def make_handler(
    *,
    token: str = "",
    webhook_secret: str = "",
    trace_path: str | None = None,
    queue_path: str | None = None,
):
    class IntegralHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _check_auth(self) -> bool:
            if not token:
                return True
            auth = self.headers.get("Authorization", "")
            return auth == f"Bearer {token}"

        def _send_json(self, code: int, payload: Any) -> None:
            raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_raw(self) -> bytes:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return b""
            return self.rfile.read(length)

        def _read_json(self, raw: bytes) -> Dict[str, Any]:
            if not raw:
                return {}
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                return {}

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/" and os.path.isfile(CONSOLE_HTML):
                with open(CONSOLE_HTML, "rb") as fh:
                    raw = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if not self._check_auth():
                self._send_json(401, {"ok": False, "error": "unauthorized"})
                return

            if path == "/api/status":
                self._send_json(200, integral.status_report())
            elif path == "/api/held":
                self._send_json(200, integral_confirm.list_held(queue_path=queue_path))
            elif path == "/api/trace":
                self._send_json(200, integral_loop.read_recent_traces(limit=20, trace_path=trace_path))
            else:
                self._send_json(404, {"ok": False, "error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            raw = self._read_raw()

            # Signed webhook route authenticates via X-Integral-Signature HMAC-SHA256.
            if path.startswith("/webhook/"):
                source = path.split("/webhook/", 1)[1].strip() or "webhook"
                sig = self.headers.get("X-Integral-Signature", "")
                res = integral_webhook.handle_webhook(
                    source,
                    raw,
                    sig,
                    webhook_secret,
                    trace_path=trace_path,
                    queue_path=queue_path,
                )
                self._send_json(int(res.get("status", 200)), res)
                return

            if not self._check_auth():
                self._send_json(401, {"ok": False, "error": "unauthorized"})
                return

            data = self._read_json(raw)
            if path == "/api/run":
                text = str(data.get("text", "")).strip()
                max_active = int(data.get("max_active", 2))
                res = integral.run_command(
                    text,
                    max_active=max_active,
                    trace_path=trace_path,
                    queue_path=queue_path,
                )
                self._send_json(200, res)
            elif path == "/api/approve":
                aid = str(data.get("id", "")).strip()
                res = integral_confirm.approve(
                    aid,
                    integral_organs.build_handlers()["kerykon"],
                    queue_path=queue_path,
                )
                self._send_json(200 if res.get("ok") else 404, res)
            elif path == "/api/deny":
                aid = str(data.get("id", "")).strip()
                res = integral_confirm.deny(aid, queue_path=queue_path)
                self._send_json(200 if res.get("ok") else 404, res)
            else:
                self._send_json(404, {"ok": False, "error": "not found"})

    return IntegralHandler


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tpath = os.path.join(tmp, "trace.jsonl")
        qpath = os.path.join(tmp, "queue.json")
        wsec = "selftest-hook-secret"
        handler = make_handler(token="", webhook_secret=wsec, trace_path=tpath, queue_path=qpath)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = srv.server_address[1]
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()

        try:
            def _get(p: str) -> Any:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{p}", timeout=3) as r:
                    return json.loads(r.read().decode("utf-8"))

            def _post(p: str, payload: Dict[str, Any], headers: Dict[str, str] | None = None) -> Any:
                raw = json.dumps(payload).encode("utf-8")
                hdrs = {"Content-Type": "application/json"}
                if headers:
                    hdrs.update(headers)
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}{p}",
                    data=raw,
                    headers=hdrs,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3) as r:
                    return json.loads(r.read().decode("utf-8"))

            st = _get("/api/status")
            if "organs" not in st or "senses" not in st:
                return 0

            # Signed Thal webhook route check
            wbody = json.dumps({"text": "remember shared note"}).encode("utf-8")
            wsig = integral_webhook.sign_payload(wbody, wsec)
            wreq = urllib.request.Request(
                f"http://127.0.0.1:{port}/webhook/thal",
                data=wbody,
                headers={"Content-Type": "application/json", "X-Integral-Signature": wsig},
                method="POST",
            )
            with urllib.request.urlopen(wreq, timeout=3) as r:
                wres = json.loads(r.read().decode("utf-8"))
                if not wres.get("ok") or wres.get("source") != "thal":
                    return 0

            old_k = os.environ.get("INTEGRAL_KERYKON_CMD")
            os.environ["INTEGRAL_KERYKON_CMD"] = "python3 -c 'import sys; print(\"ok:\" + sys.argv[1])'"
            try:
                run_res = _post("/api/run", {"text": "send email", "max_active": 2})
                if not run_res.get("ok") or len(run_res.get("queued", [])) != 1:
                    return 0

                held = _get("/api/held")
                if len(held) != 1:
                    return 0

                aid = held[0]["id"]
                app_res = _post("/api/approve", {"id": aid})
                if not app_res.get("ok"):
                    return 0

                if len(_get("/api/held")) != 0:
                    return 0

                traces = _get("/api/trace")
                if len(traces) != 2:
                    return 0
            finally:
                if old_k is None:
                    os.environ.pop("INTEGRAL_KERYKON_CMD", None)
                else:
                    os.environ["INTEGRAL_KERYKON_CMD"] = old_k
        finally:
            srv.shutdown()
            srv.server_close()

    return 1


def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1

    token = os.environ.get("INTEGRAL_TOKEN", "").strip()
    wsec = os.environ.get("INTEGRAL_WEBHOOK_SECRET", "").strip()
    srv = ThreadingHTTPServer(
        (DEFAULT_HOST, DEFAULT_PORT),
        make_handler(token=token, webhook_secret=wsec),
    )
    print(f"Integral Intelligence listening on http://{DEFAULT_HOST}:{DEFAULT_PORT}/")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
