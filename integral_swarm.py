#!/usr/bin/env python3
"""integral_swarm.py — Multi-node swarm coordination for Integral Intelligence (∫).

Pure-integer, zero-dependency fleet primitives:
  - Node heartbeat registry (alive / stale detection)
  - Battery & load-scored task auction (picks healthiest available body)
  - Conflict-free grid zone / resource leases with TTL expiry
  - Swarm-wide emergency stop broadcast
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Set


class SwarmCoordinator:
    """Coordinates multiple Integral-powered bodies or worker nodes."""

    def __init__(self, *, stale_ms: int = 1000) -> None:
        self.stale_ms = max(1, int(stale_ms))
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.leases: Dict[str, Dict[str, Any]] = {}
        self.estopped = False

    def heartbeat(
        self,
        node_id: str,
        *,
        now_ms: int,
        batt_mv: int,
        load_pct: int,
        caps: List[str] | None = None,
    ) -> None:
        self.nodes[node_id] = {
            "id": node_id,
            "last_ms": int(now_ms),
            "batt_mv": int(batt_mv),
            "load_pct": max(0, min(100, int(load_pct))),
            "caps": set(caps or []),
            "estop": self.estopped,
        }

    def alive_nodes(self, now_ms: int) -> List[Dict[str, Any]]:
        return [
            n for n in self.nodes.values()
            if (int(now_ms) - n["last_ms"]) <= self.stale_ms and not n["estop"]
        ]

    def assign_task(self, required_cap: str, now_ms: int) -> str | None:
        """Pure-integer auction: highest battery minus load penalty among alive nodes."""
        if self.estopped:
            return None
        best_id: str | None = None
        best_score = -10**9
        for n in self.alive_nodes(now_ms):
            if required_cap and required_cap not in n["caps"]:
                continue
            score = n["batt_mv"] - (n["load_pct"] * 20)
            if score > best_score:
                best_score = score
                best_id = n["id"]
        return best_id

    def acquire_zone(self, zone: str, node_id: str, now_ms: int, ttl_ms: int = 500) -> bool:
        """Grant exclusive lease on a grid zone or shared resource until TTL expires."""
        cur = self.leases.get(zone)
        if cur is not None and int(now_ms) < cur["expires_ms"] and cur["owner"] != node_id:
            return False
        self.leases[zone] = {"owner": node_id, "expires_ms": int(now_ms) + max(1, int(ttl_ms))}
        return True

    def broadcast_estop(self) -> int:
        """Latch swarm-wide E-stop across every registered node."""
        self.estopped = True
        for n in self.nodes.values():
            n["estop"] = True
        return len(self.nodes)


def selftest() -> int:
    sw = SwarmCoordinator(stale_ms=500)
    sw.heartbeat("rover-a", now_ms=1000, batt_mv=4000, load_pct=60, caps=["drive", "vision"])
    sw.heartbeat("rover-b", now_ms=1000, batt_mv=3900, load_pct=10, caps=["drive"])
    sw.heartbeat("rover-stale", now_ms=200, batt_mv=4200, load_pct=0, caps=["drive"])

    # rover-a: 4000 - 1200 = 2800; rover-b: 3900 - 200 = 3700 -> rover-b wins drive
    if sw.assign_task("drive", now_ms=1100) != "rover-b":
        return 0
    if sw.assign_task("vision", now_ms=1100) != "rover-a":
        return 0

    # Exclusive zone lease prevents collision until TTL expires
    if not sw.acquire_zone("cell_2_3", "rover-a", now_ms=1000, ttl_ms=300):
        return 0
    if sw.acquire_zone("cell_2_3", "rover-b", now_ms=1100, ttl_ms=300):
        return 0
    if not sw.acquire_zone("cell_2_3", "rover-b", now_ms=1350, ttl_ms=300):
        return 0

    # Broadcast E-stop halts entire swarm immediately
    count = sw.broadcast_estop()
    if count != 3:
        return 0
    if sw.assign_task("drive", now_ms=1100) is not None:
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"ok": True, "module": "integral_swarm"}, sort_keys=True))
