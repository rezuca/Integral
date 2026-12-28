#!/usr/bin/env python3
"""integral_sync.py — Encrypted zero-cloud cross-device sync bundle for Integral (∫).

Packs trace, held queue, and memory state into a single SHA-256-verified,
PBKDF2-HMAC-SHA256 Encrypt-then-MAC (`INT-SHIELD:`) envelope so state moves
cleanly between Termux, PC, and Client with zero cloud dependency.
"""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any, Dict, List

import integral_shield


def _digest(payload_str: str) -> str:
    return hashlib.sha256(payload_str.encode("utf-8")).hexdigest()


def pack_sync(
    bundle: Dict[str, Any],
    passphrase: str,
    *,
    device_id: str = "termux",
    iterations: int = integral_shield.PBKDF2_ITERS,
) -> Dict[str, Any]:
    if not passphrase:
        return {"ok": False, "error": "empty passphrase"}
    inner = json.dumps({"device": str(device_id), "data": bundle}, sort_keys=True, separators=(",", ":"))
    sha = _digest(inner)
    envelope = integral_shield.seal_secret(json.dumps({"sha256": sha, "inner": inner}, sort_keys=True), passphrase, iterations=iterations)
    return {"ok": True, "sha256": sha, "envelope": envelope}


def unpack_sync(envelope: str, passphrase: str) -> Dict[str, Any]:
    opened = integral_shield.open_secret(envelope, passphrase)
    if not opened.get("ok"):
        return {"ok": False, "error": opened.get("error", "decrypt failed")}
    try:
        outer = json.loads(opened["plaintext"])
        sha = str(outer["sha256"])
        inner = str(outer["inner"])
        if _digest(inner) != sha:
            return {"ok": False, "error": "sha256 mismatch"}
        payload = json.loads(inner)
        return {"ok": True, "device": payload.get("device", "unknown"), "sha256": sha, "data": payload.get("data", {})}
    except Exception:
        return {"ok": False, "error": "malformed sync payload"}


def selftest() -> int:
    packed = pack_sync({"traces": 3, "held": [], "mode": "balanced"}, "sync-key", device_id="phone", iterations=15_000)
    if not packed["ok"]:
        return 0
    unpacked = unpack_sync(packed["envelope"], "sync-key")
    if not unpacked["ok"] or unpacked["device"] != "phone" or unpacked["data"]["traces"] != 3:
        return 0
    if unpack_sync(packed["envelope"], "wrong")["ok"]:
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_sync.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
