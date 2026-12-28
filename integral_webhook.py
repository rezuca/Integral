#!/usr/bin/env python3
"""integral_webhook.py — HMAC-SHA256 webhook verifier for Thal & Nema events.

Verifies X-Integral-Signature (hex SHA-256 HMAC) using constant-time comparison,
rejects tampered or unsigned payloads, and routes verified events into integral.run_command().
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import tempfile
from typing import Any, Dict

import integral


def sign_payload(raw_body: bytes, secret: str) -> str:
    """Compute lowercase hex HMAC-SHA256 signature for raw request bytes."""
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def verify_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    """Constant-time verification of an incoming HMAC-SHA256 signature."""
    if not secret or not signature:
        return False
    expected = sign_payload(raw_body, secret)
    return hmac.compare_digest(expected, signature.strip().lower())


def handle_webhook(
    source: str,
    raw_body: bytes,
    signature: str,
    secret: str,
    *,
    max_active: int = 2,
    trace_path: str | None = None,
    queue_path: str | None = None,
) -> Dict[str, Any]:
    """Verify HMAC signature and execute a Thal/Nema event through Integral."""
    if not verify_signature(raw_body, signature, secret):
        return {"ok": False, "error": "invalid signature", "status": 401}

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"ok": False, "error": "invalid json", "status": 400}

    if not isinstance(payload, dict):
        return {"ok": False, "error": "payload must be object", "status": 400}

    text = str(payload.get("text", "")).strip()
    if not text:
        return {"ok": False, "error": "missing text", "status": 400}

    res = integral.run_command(
        text,
        source=source,
        max_active=max_active,
        trace_path=trace_path,
        queue_path=queue_path,
    )
    res["status"] = 200
    return res


def selftest() -> int:
    secret = os.environ.get("INTEGRAL_WEBHOOK_SECRET", "test-webhook-secret")
    body = json.dumps({"text": "remember this shared link from thal"}).encode("utf-8")
    sig = sign_payload(body, secret)

    if not verify_signature(body, sig, secret):
        return 0
    if verify_signature(body, "deadbeef", secret):
        return 0
    if verify_signature(body + b" ", sig, secret):
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        tpath = os.path.join(tmp, "trace.jsonl")
        qpath = os.path.join(tmp, "queue.json")

        bad = handle_webhook("thal", body, "bad-sig", secret, trace_path=tpath, queue_path=qpath)
        if bad.get("ok") is not False or bad.get("status") != 401:
            return 0

        good = handle_webhook("thal", body, sig, secret, trace_path=tpath, queue_path=qpath)
        if not good.get("ok") or good.get("status") != 200:
            return 0
        if good.get("source") != "thal":
            return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"ok": True, "algo": "hmac-sha256"}, sort_keys=True))
