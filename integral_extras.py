#!/usr/bin/env python3
"""integral_extras.py — Ecosystem adapters for Argon, Nema, Client HUD, and LAN delta sync."""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List


def argon_recipe() -> Dict[str, Any]:
    """Generate a minimal Argon container recipe for running Integral isolated."""
    return {
        "name": "integral",
        "entrypoint": ["python3", "integral_server.py"],
        "env": ["INTEGRAL_HOST=127.0.0.1", "INTEGRAL_PORT=7340"],
        "volumes": ["./state:/state"],
    }


def nema_rule_target(url: str = "http://127.0.0.1:7340/webhook/nema") -> Dict[str, Any]:
    """Generate a Nema rule-target block forwarding sensor events into Integral."""
    return {
        "id": "integral_forward",
        "match": {"events": ["battery", "charging", "wifi", "share"]},
        "target": {"method": "POST", "url": url, "sign_header": "X-Integral-Signature"},
    }


def client_hud_snapshot(weights: Dict[str, int], scar_decision: str) -> Dict[str, Any]:
    """Format live weights into a lightweight snapshot for Client AR HUD."""
    return {
        "paradigm": "integral",
        "symbol": "∫",
        "boundary": scar_decision,
        "organs": weights,
        "total": sum(int(v) for v in weights.values()),
    }


def delta_sync_diff(local_ids: List[str], remote_ids: List[str]) -> Dict[str, List[str]]:
    """Compute minimal ID sets needed to sync two Integral/Mneme peers."""
    ls = set(local_ids)
    rs = set(remote_ids)
    return {
        "push_to_remote": sorted(ls - rs),
        "pull_from_remote": sorted(rs - ls),
    }


def selftest() -> int:
    if argon_recipe()["name"] != "integral":
        return 0
    if nema_rule_target()["target"]["method"] != "POST":
        return 0
    hud = client_hud_snapshot({"zeux": 1000, "mneme": 1000}, "allow")
    if hud["total"] != 2000 or hud["symbol"] != "∫":
        return 0
    diff = delta_sync_diff(["a", "b"], ["b", "c"])
    if diff["push_to_remote"] != ["a"] or diff["pull_from_remote"] != ["c"]:
        return 0
    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)
    print(json.dumps({"argon": argon_recipe(), "nema": nema_rule_target()}, sort_keys=True))
