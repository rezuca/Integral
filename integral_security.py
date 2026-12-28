#!/usr/bin/env python3
"""integral_security.py — Taint tracking, signed approvals, rate limiting, redaction, and audit log."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sys
import tempfile
import time
from typing import Any, Dict, List

UNTRUSTED_SOURCES = {"web", "thal", "webhook", "ocr", "email"}

SECRET_PATTERNS = (
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"(sk-[A-Za-z0-9]{8,})"),
    re.compile(r"(ghp_[A-Za-z0-9]{8,})"),
    re.compile(r"(token=)[^\s&]+", re.IGNORECASE),
)


def classify_taint(source: str) -> str:
    s = source.strip().lower()
    if s in UNTRUSTED_SOURCES or s.startswith("webhook:"):
        return "untrusted_external"
    if s in ("cli", "local"):
        return "user_cli"
    return "mixed"


def enforce_taint_gate(scar_decision: str, taint: str, need_action: bool) -> str:
    """Never allow untrusted external input to trigger Kerykon without confirmation."""
    if scar_decision == "deny":
        return "deny"
    if need_action and taint == "untrusted_external" and scar_decision == "allow":
        return "confirm"
    return scar_decision


def sign_approval(action_id: str, organ: str, secret: str) -> str:
    msg = f"{action_id}:{organ}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_approval(action_id: str, organ: str, token: str, secret: str) -> bool:
    if not secret or not token:
        return False
    expected = sign_approval(action_id, organ, secret)
    return hmac.compare_digest(expected, token.strip().lower())


def redact_secrets(text: str) -> str:
    out = text
    for pat in SECRET_PATTERNS:
        if pat.groups >= 1 and pat.pattern.startswith("("):
            out = pat.sub(lambda m: f"{m.group(1)}[REDACTED]" if m.group(1).endswith((" ", "=")) else "[REDACTED]", out)
        else:
            out = pat.sub("[REDACTED]", out)
    return out


def check_organ_allowlist(organ: str, command_text: str, denylist: Dict[str, List[str]]) -> bool:
    blocked = denylist.get(organ, [])
    low = command_text.lower()
    return not any(b.lower() in low for b in blocked)


class RateLimiter:
    """Simple integer sliding-window rate limiter per client key."""

    def __init__(self, max_requests: int = 30, window_sec: int = 60) -> None:
        self.max_requests = max(1, max_requests)
        self.window_sec = max(1, window_sec)
        self._hits: Dict[str, List[int]] = {}

    def allow(self, key: str, now_ts: int | None = None) -> bool:
        now = int(time.time()) if now_ts is None else now_ts
        cutoff = now - self.window_sec
        hist = [t for t in self._hits.get(key, []) if t > cutoff]
        if len(hist) >= self.max_requests:
            self._hits[key] = hist
            return False
        hist.append(now)
        self._hits[key] = hist
        return True


def append_audit(
    audit_path: str,
    action: str,
    decision: str,
    detail: str,
    *,
    taint: str = "user_cli",
) -> None:
    record = {
        "ts": int(time.time()),
        "action": action,
        "decision": decision,
        "taint": taint,
        "detail": redact_secrets(detail),
    }
    with open(audit_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n")


def selftest() -> int:
    taint = classify_taint("thal")
    if taint != "untrusted_external":
        return 0
    if enforce_taint_gate("allow", taint, True) != "confirm":
        return 0
    if enforce_taint_gate("deny", taint, True) != "deny":
        return 0

    sig = sign_approval("abcd1234", "kerykon", "my-secret")
    if not verify_approval("abcd1234", "kerykon", sig, "my-secret"):
        return 0
    if verify_approval("abcd1234", "kerykon", "wrong", "my-secret"):
        return 0

    redacted = redact_secrets("Authorization: Bearer abc.def.ghi sk-1234567890abcd")
    if "abc.def.ghi" in redacted or "sk-1234567890abcd" in redacted:
        return 0

    if check_organ_allowlist("kerykon", "run mkfs /dev/sda", {"kerykon": ["mkfs"]}):
        return 0

    rl = RateLimiter(max_requests=2, window_sec=10)
    if not rl.allow("ip1", now_ts=100):
        return 0
    if not rl.allow("ip1", now_ts=101):
        return 0
    if rl.allow("ip1", now_ts=102):
        return 0
    if not rl.allow("ip1", now_ts=111):
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        apath = os.path.join(tmp, "audit.jsonl")
        append_audit(apath, "run", "deny", "token=supersecret123", taint=taint)
        with open(apath, "r", encoding="utf-8") as fh:
            line = fh.read()
            if "supersecret123" in line:
                return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)
    print(json.dumps({"ok": True, "module": "integral_security"}, sort_keys=True))
