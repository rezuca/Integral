#!/usr/bin/env python3
"""integral_subbot_bus.py — Signed, bounded inter-sub-bot message bus for Integral (∫).

Lets scoped sub-bots coordinate safely without shared memory or uncontrolled RPC:
  - HMAC-SHA256 signed envelopes using SubBotManager's local secret
  - Topic allowlist: `telemetry`, `task`, `result`, `alert`, `estop`
  - Hard caps: MAX_PAYLOAD_BYTES=1024, MAX_QUEUE=128, integer TTL expiration
  - Any `estop` message automatically invokes `SubBotManager.estop_all()`
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

import integral_subbot

VALID_TOPICS = frozenset({"telemetry", "task", "result", "alert", "estop"})
MAX_PAYLOAD_BYTES = 1024
MAX_QUEUE = 128
DEFAULT_TTL_S = 300


def _sign(secret: str, envelope: Dict[str, Any]) -> str:
    body = json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()[:24]


class SubBotBus:
    """Zero-dependency, HMAC-authenticated local message bus for sub-bots."""

    def __init__(self, mgr: Optional[integral_subbot.SubBotManager] = None) -> None:
        self.mgr = mgr or integral_subbot.SubBotManager()
        self.bus_path = os.path.join(self.mgr.root, "bus.jsonl")

    def _secret(self) -> str:
        return str(self.mgr.state.get("secret", "integral"))

    def _load_valid(self, now_ts: Optional[int] = None) -> List[Dict[str, Any]]:
        if not os.path.isfile(self.bus_path):
            return []
        now = int(time.time()) if now_ts is None else int(now_ts)
        secret = self._secret()
        kept: List[Dict[str, Any]] = []
        with open(self.bus_path, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                sig = str(item.pop("sig", ""))
                if sig != _sign(secret, item):
                    continue
                if int(item.get("expires_at", 0)) < now:
                    continue
                item["sig"] = sig
                kept.append(item)
        return kept[-MAX_QUEUE:]

    def _write_all(self, msgs: List[Dict[str, Any]]) -> None:
        os.makedirs(self.mgr.root, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".bus_", dir=self.mgr.root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                for m in msgs[-MAX_QUEUE:]:
                    f.write(json.dumps(m, sort_keys=True) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.bus_path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def send(
        self,
        sender: str,
        recipient: str,
        topic: str,
        payload: Dict[str, Any],
        ttl_s: int = DEFAULT_TTL_S,
        now_ts: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Publish a signed, bounded message; `estop` topic halts all active sub-bots."""
        if topic not in VALID_TOPICS:
            return {"ok": False, "error": "invalid_topic", "valid": sorted(VALID_TOPICS)}
        if not isinstance(payload, dict):
            return {"ok": False, "error": "payload_must_be_dict"}
        raw_payload = json.dumps(payload, sort_keys=True)
        if len(raw_payload.encode("utf-8")) > MAX_PAYLOAD_BYTES:
            return {"ok": False, "error": "payload_too_large", "max_bytes": MAX_PAYLOAD_BYTES}

        now = int(time.time()) if now_ts is None else int(now_ts)
        ttl = max(1, min(3600, int(ttl_s)))
        env: Dict[str, Any] = {
            "from": str(sender),
            "to": str(recipient),
            "topic": topic,
            "payload": payload,
            "ts": now,
            "expires_at": now + ttl,
        }
        env["sig"] = _sign(self._secret(), env)

        msgs = self._load_valid(now_ts=now)
        msgs.append(env)
        self._write_all(msgs)

        estop_res = None
        if topic == "estop":
            estop_res = self.mgr.estop_all()

        out: Dict[str, Any] = {"ok": True, "topic": topic, "to": recipient, "sig": env["sig"][:12]}
        if estop_res is not None:
            out["estop"] = estop_res
        return out

    def poll(self, recipient: str, topic: Optional[str] = None, now_ts: Optional[int] = None) -> List[Dict[str, Any]]:
        """Read non-expired, validly signed messages addressed to `recipient` or `*`."""
        msgs = self._load_valid(now_ts=now_ts)
        out: List[Dict[str, Any]] = []
        for m in msgs:
            if m.get("to") in (recipient, "*"):
                if topic is None or m.get("topic") == topic:
                    out.append(m)
        return out

    def clear(self) -> Dict[str, Any]:
        self._write_all([])
        return {"ok": True, "cleared": True}


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_bus_test_") as td:
        mgr = integral_subbot.SubBotManager(root=os.path.join(td, "subbots"))
        mgr.spawn("scout_a", role="scout", allowed_skills=[], energy_budget=100)
        mgr.spawn("worker_b", role="worker", allowed_skills=[], energy_budget=100)
        bus = SubBotBus(mgr=mgr)

        # 1. Valid message round-trip
        s1 = bus.send("scout_a", "worker_b", "task", {"target": "sector_2"}, ttl_s=60, now_ts=1000)
        if not s1.get("ok"):
            return 0
        inbox = bus.poll("worker_b", now_ts=1010)
        if len(inbox) != 1 or inbox[0]["payload"]["target"] != "sector_2":
            return 0

        # 2. TTL expiration drops stale messages
        if bus.poll("worker_b", now_ts=2000):
            return 0

        # 3. Oversized payload rejected
        big = bus.send("scout_a", "worker_b", "telemetry", {"blob": "x" * 2000}, now_ts=1000)
        if big.get("ok") or big.get("error") != "payload_too_large":
            return 0

        # 4. Tampered line ignored on read
        with open(bus.bus_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"from": "evil", "to": "worker_b", "topic": "task", "payload": {}, "ts": 1000, "expires_at": 5000, "sig": "deadbeef"}) + "\n")
        if len(bus.poll("worker_b", now_ts=1010)) != 1:
            return 0

        # 5. E-stop broadcast automatically halts entire swarm
        es = bus.send("scout_a", "*", "estop", {"reason": "stall_detected"}, now_ts=1020)
        if not es.get("ok") or sorted(es["estop"]["estopped"]) != ["scout_a", "worker_b"]:
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    bus = SubBotBus()
    print(json.dumps({"messages": bus.poll("*")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
