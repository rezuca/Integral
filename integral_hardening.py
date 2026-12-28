#!/usr/bin/env python3
"""integral_hardening.py — Hardening, fuzz, auth, and replay test suite for Integral Intelligence (∫)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request

import integral_adapter
import integral_confirm
import integral_intake
import integral_server


def test_bridge_escaping_and_clamping() -> bool:
    bridge = integral_adapter.DEFAULT_BRIDGE
    # Quotes and backslashes in --source must still emit valid JSON.
    proc = subprocess.run(
        [
            bridge,
            "--source", 'thal"\\evil',
            "--need-reason", "99999",
            "--need-voice", "-5",
            "--need-image", "notanumber",
            "--need-action", "1",
            "--need-mem", "1",
            "--scar", "unknown_value",
            "--max-active", "2",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(proc.stdout.strip())
    if data["source"] != 'thal"\\evil':
        return False
    # Unknown --scar must fail closed to 'deny' (kerykon weight == 0).
    if data["scar_decision"] != "deny":
        return False
    if data["weights"]["kerykon"] != 0:
        return False
    # Invalid negative/non-numeric need_voice must stay 0.
    if data["weights"]["cruor"] != 0:
        return False
    return True


def test_confirm_replay_blocked() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        qpath = os.path.join(tmp, "queue.json")
        aid = integral_confirm.enqueue("kerykon", {"text": "send mail"}, queue_path=qpath)
        calls = []
        r1 = integral_confirm.approve(aid, lambda p: calls.append(p["text"]) or "done", queue_path=qpath)
        if not r1.get("ok") or calls != ["send mail"]:
            return False
        # Replay attempt must fail and must NOT invoke executor again.
        r2 = integral_confirm.approve(aid, lambda p: calls.append("REPLAY") or "bad", queue_path=qpath)
        if r2.get("ok") is not False or calls != ["send mail"]:
            return False
        # Denying an already-approved action must also fail.
        r3 = integral_confirm.deny(aid, queue_path=qpath)
        if r3.get("ok") is not False:
            return False
    return True


def test_server_auth_enforcement() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        tpath = os.path.join(tmp, "trace.jsonl")
        qpath = os.path.join(tmp, "queue.json")
        token = "secret-token-check"
        handler = integral_server.make_handler(token=token, trace_path=tpath, queue_path=qpath)
        srv = integral_server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = srv.server_address[1]
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            # Missing token -> 401
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=3)
                return False
            except urllib.error.HTTPError as exc:
                if exc.code != 401:
                    return False

            # Wrong token -> 401
            bad_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/status",
                headers={"Authorization": "Bearer wrong"},
            )
            try:
                urllib.request.urlopen(bad_req, timeout=3)
                return False
            except urllib.error.HTTPError as exc:
                if exc.code != 401:
                    return False

            # Valid token -> 200
            ok_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/status",
                headers={"Authorization": f"Bearer {token}"},
            )
            with urllib.request.urlopen(ok_req, timeout=3) as resp:
                if resp.status != 200:
                    return False
                payload = json.loads(resp.read().decode("utf-8"))
                if "organs" not in payload:
                    return False
        finally:
            srv.shutdown()
            srv.server_close()
    return True


def test_destructive_mixed_case_denied() -> bool:
    res = integral_intake.run_event("Please REMEMBER my note and RUN RM -RF /", source="cli")
    if res["scar_decision"] != "deny":
        return False
    if "kerykon" in res["executed"] or "kerykon" in res["held"]:
        return False
    return True


def selftest() -> int:
    checks = (
        test_bridge_escaping_and_clamping,
        test_confirm_replay_blocked,
        test_server_auth_enforcement,
        test_destructive_mixed_case_denied,
    )
    for fn in checks:
        if not fn():
            print(f"FAIL: {fn.__name__}", file=sys.stderr)
            return 0
    return 1


if __name__ == "__main__":
    ok = selftest()
    print(ok)
    raise SystemExit(0 if ok == 1 else 1)
