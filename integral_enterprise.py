#!/usr/bin/env python3
"""integral_enterprise.py — Multi-tenant RBAC, idempotency, hash-chained audit, and shadow mode.

Zero external dependencies; supports all organs including Kinesis (video).
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from typing import Any, Dict, List, Set

ALL_ORGANS: Set[str] = {"mneme", "kerykon", "zeux", "cruor", "eikon", "kinesis"}


class TenantRegistry:
    """Per-tenant organ allowlists, roles, and concurrency ceilings."""

    def __init__(self) -> None:
        self._tenants: Dict[str, Dict[str, Any]] = {}

    def register(
        self,
        tenant_id: str,
        *,
        allowed_organs: List[str],
        max_active: int = 2,
        roles: Dict[str, str] | None = None,
    ) -> None:
        clean = [o for o in allowed_organs if o in ALL_ORGANS]
        self._tenants[tenant_id] = {
            "allowed_organs": set(clean),
            "max_active": max(0, int(max_active)),
            "roles": dict(roles or {}),
        }

    def authorize(self, tenant_id: str, user_id: str, organ: str) -> Dict[str, Any]:
        t = self._tenants.get(tenant_id)
        if not t:
            return {"ok": False, "reason": "unknown tenant"}
        role = t["roles"].get(user_id)
        if not role:
            return {"ok": False, "reason": "unknown user"}
        if organ not in t["allowed_organs"]:
            return {"ok": False, "reason": "organ not allowed for tenant"}
        if organ == "kerykon" and role == "viewer":
            return {"ok": False, "reason": "viewer cannot trigger kerykon"}
        return {"ok": True, "role": role, "max_active": t["max_active"]}


class IdempotencyStore:
    """Prevents duplicate retries with the same request_id from running twice."""

    def __init__(self) -> None:
        self._seen: Dict[str, Dict[str, Any]] = {}

    def get(self, request_id: str) -> Dict[str, Any] | None:
        return self._seen.get(request_id)

    def store(self, request_id: str, result: Dict[str, Any]) -> None:
        self._seen[request_id] = dict(result)


class HashChainAudit:
    """Append-only SHA-256 hash-chained audit ledger (tamper-evident)."""

    def __init__(self) -> None:
        self.entries: List[Dict[str, Any]] = []

    @staticmethod
    def _digest(prev_hash: str, payload: Dict[str, Any]) -> str:
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        return hashlib.sha256(f"{prev_hash}:{body}".encode("utf-8")).hexdigest()

    def append(self, tenant_id: str, action: str, decision: str) -> Dict[str, Any]:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        payload = {
            "seq": len(self.entries) + 1,
            "ts": int(time.time()),
            "tenant": tenant_id,
            "action": action,
            "decision": decision,
        }
        rec = {"payload": payload, "prev_hash": prev, "hash": self._digest(prev, payload)}
        self.entries.append(rec)
        return rec

    def verify(self) -> bool:
        prev = "0" * 64
        for rec in self.entries:
            if rec.get("prev_hash") != prev:
                return False
            expected = self._digest(prev, rec["payload"])
            if rec.get("hash") != expected:
                return False
            prev = expected
        return True


def shadow_compare(live_weights: Dict[str, int], candidate_weights: Dict[str, int]) -> Dict[str, Any]:
    """Compare a live plan with a shadow candidate without executing the candidate."""
    diffs: Dict[str, Dict[str, int]] = {}
    keys = sorted(set(live_weights.keys()) | set(candidate_weights.keys()))
    for k in keys:
        lv = int(live_weights.get(k, 0))
        cv = int(candidate_weights.get(k, 0))
        if lv != cv:
            diffs[k] = {"live": lv, "shadow": cv}
    return {"diverged": len(diffs) > 0, "diffs": diffs}


def selftest() -> int:
    # 1. Multi-tenant RBAC (including Kinesis video organ)
    reg = TenantRegistry()
    reg.register(
        "acme",
        allowed_organs=["mneme", "zeux", "eikon", "kinesis", "kerykon"],
        max_active=3,
        roles={"alice": "admin", "bob": "viewer"},
    )
    reg.register(
        "readonly_co",
        allowed_organs=["mneme", "zeux"],
        max_active=1,
        roles={"carol": "operator"},
    )
    if not reg.authorize("acme", "alice", "kinesis")["ok"]:
        return 0
    if reg.authorize("acme", "bob", "kerykon")["ok"]:
        return 0
    if reg.authorize("readonly_co", "carol", "kerykon")["ok"]:
        return 0

    # 2. Idempotency store
    idem = IdempotencyStore()
    idem.store("req-1", {"ok": True, "total": 2000})
    hit = idem.get("req-1")
    if not hit or hit["total"] != 2000:
        return 0
    if idem.get("req-missing") is not None:
        return 0

    # 3. Tamper-evident hash chain
    audit = HashChainAudit()
    audit.append("acme", "run", "allow")
    audit.append("acme", "kerykon", "confirm")
    if not audit.verify():
        return 0
    audit.entries[0]["payload"]["decision"] = "deny"
    if audit.verify():
        return 0

    # 4. Shadow mode diff
    diff = shadow_compare({"zeux": 1000, "kinesis": 0}, {"zeux": 1000, "kinesis": 500})
    if not diff["diverged"] or diff["diffs"]["kinesis"]["shadow"] != 500:
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"ok": True, "organs": sorted(ALL_ORGANS)}, sort_keys=True))
