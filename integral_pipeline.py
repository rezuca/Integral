#!/usr/bin/env python3
"""integral_pipeline.py — Declarative organ & robotics pipeline runner for Integral (∫).

Chains steps under a strict pure-integer energy ceiling (`ceiling_budget`),
pausing automatically at Scar whenever a step declares `external=True` and
stopping cleanly if any step would breach the energy asymptote.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Callable, Dict, List


def run_pipeline(
    steps: List[Dict[str, Any]],
    handlers: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] | None = None,
    *,
    ceiling_budget: int = 3000,
    scar_mode: str = "confirm",
) -> Dict[str, Any]:
    """Execute ordered steps within an integer budget with Scar pause gating."""
    energy_used = 0
    completed: List[Dict[str, Any]] = []
    paused: Dict[str, Any] | None = None
    hmap = handlers or {}

    for idx, step in enumerate(steps):
        organ = str(step.get("organ", "zeux"))
        cost = max(0, int(step.get("cost", 500)))
        external = bool(step.get("external", False))

        if energy_used + cost > int(ceiling_budget):
            return {
                "ok": False,
                "status": "budget_exceeded",
                "stopped_at": idx,
                "organ": organ,
                "energy_used": energy_used,
                "ceiling_budget": int(ceiling_budget),
                "completed": completed,
            }

        if external and scar_mode in ("confirm", "deny"):
            paused = {"step": idx, "organ": organ, "reason": f"scar_{scar_mode}"}
            return {
                "ok": True,
                "status": "paused_by_scar" if scar_mode == "confirm" else "denied_by_scar",
                "paused": paused,
                "energy_used": energy_used,
                "completed": completed,
            }

        fn = hmap.get(organ)
        res = fn(step) if fn else {"status": "ok", "organ": organ}
        energy_used += cost
        completed.append({"step": idx, "organ": organ, "cost": cost, "result": res})

    return {
        "ok": True,
        "status": "completed",
        "energy_used": energy_used,
        "ceiling_budget": int(ceiling_budget),
        "completed": completed,
    }


def selftest() -> int:
    steps = [
        {"organ": "thal", "cost": 250},
        {"organ": "zeux", "cost": 1000},
        {"organ": "eikon", "cost": 750},
        {"organ": "kerykon", "cost": 500, "external": True},
    ]
    r1 = run_pipeline(steps, ceiling_budget=3000, scar_mode="confirm")
    if not r1["ok"] or r1["status"] != "paused_by_scar" or len(r1["completed"]) != 3:
        return 0
    r2 = run_pipeline(steps, ceiling_budget=1500, scar_mode="allow")
    if r2["ok"] or r2["status"] != "budget_exceeded" or r2["stopped_at"] != 2:
        return 0
    r3 = run_pipeline(steps, ceiling_budget=3000, scar_mode="allow")
    if not r3["ok"] or r3["status"] != "completed" or r3["energy_used"] != 2500:
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_pipeline.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
