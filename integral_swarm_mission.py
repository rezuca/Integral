#!/usr/bin/env python3
"""integral_swarm_mission.py — Coordinated multi-sub-bot mission runner for Integral (∫).

Demonstrates and executes a full least-privilege swarm workflow across:
  - `scout` (publishes signed task envelope onto SubBotBus)
  - `planner` (polls task, executes allowlisted `energy_estimator` & `risk_ranker` in sandbox)
  - `guardian` (enforces integer energy & risk ceilings; broadcasts `estop` on violation)
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List, Optional

import integral_grow
import integral_subbot
import integral_subbot_bus


def run_mission(
    steps: int = 4,
    weight: int = 150,
    parallel: int = 2,
    items: Optional[List[Dict[str, Any]]] = None,
    max_energy: int = 2000,
    max_risk: int = 200,
    root: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute one complete scout -> planner -> guardian swarm mission."""
    base = root or (os.environ.get("INTEGRAL_HOME") or os.path.join(tempfile.gettempdir(), "integral_state"))
    grow = integral_grow.GrowEngine(root=os.path.join(base, "skills"))
    if not grow.registry["skills"]:
        grow.seed_defaults()

    mgr = integral_subbot.SubBotManager(root=os.path.join(base, "subbots"), grow=grow)
    bus = integral_subbot_bus.SubBotBus(mgr=mgr)
    bus.clear()

    # Cleanly retire any previous bots with the same mission names
    for bname in ("mission_scout", "mission_planner", "mission_guardian"):
        if bname in mgr.state["bots"] and mgr.state["bots"][bname].get("status") == "active":
            mgr.retire(bname)

    mgr.spawn("mission_scout", role="scout", allowed_skills=[], energy_budget=200)
    mgr.spawn("mission_planner", role="planner", allowed_skills=["energy_estimator", "risk_ranker"], energy_budget=400)
    mgr.spawn("mission_guardian", role="auditor", allowed_skills=[], energy_budget=200)

    candidates = items if items is not None else [
        {"name": "dry_run", "impact": 2, "likelihood": 1, "reversible": True},
        {"name": "commit_move", "impact": 5, "likelihood": 3, "reversible": True},
    ]

    # 1. Scout posts signed task to planner
    bus.send(
        "mission_scout",
        "mission_planner",
        "task",
        {"steps": int(steps), "weight": int(weight), "parallel": int(parallel)},
    )
    tasks = bus.poll("mission_planner", topic="task")
    if not tasks:
        return {"ok": False, "error": "task_delivery_failed"}

    # 2. Planner runs scoped skills inside isolated python3 -I sandbox
    energy_res = mgr.dispatch("mission_planner", "energy_estimator", tasks[-1]["payload"])
    risk_res = mgr.dispatch("mission_planner", "risk_ranker", {"items": candidates})
    if not energy_res.get("ok") or not risk_res.get("ok"):
        est = bus.send("mission_guardian", "*", "estop", {"reason": "planner_skill_failed"})
        return {"ok": False, "aborted": True, "estop": est}

    total_energy = int(energy_res["result"]["total_energy"])
    ranked = risk_res["result"]["ranked"]
    top_risk = int(ranked[-1]["risk_score"]) if ranked else 0
    safest = risk_res["result"]["safest"]

    bus.send(
        "mission_planner",
        "mission_guardian",
        "result",
        {"total_energy": total_energy, "top_risk": top_risk, "safest": safest},
    )

    # 3. Guardian verifies safety ceilings; trips global estop on breach
    if total_energy > int(max_energy) or top_risk > int(max_risk):
        reason = "energy_ceiling_breached" if total_energy > int(max_energy) else "risk_ceiling_breached"
        est = bus.send("mission_guardian", "*", "estop", {"reason": reason})
        return {
            "ok": False,
            "aborted": True,
            "reason": reason,
            "total_energy": total_energy,
            "top_risk": top_risk,
            "estop": est,
        }

    # 4. Nominal completion — cleanly retire mission bots
    for bname in ("mission_scout", "mission_planner", "mission_guardian"):
        mgr.retire(bname)

    return {
        "ok": True,
        "aborted": False,
        "total_energy": total_energy,
        "peak_per_lane": int(energy_res["result"]["peak_per_lane"]),
        "top_risk": top_risk,
        "safest": safest,
        "planner_budget_left": int(energy_res["budget_left"]) - 100,
    }


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_swarm_test_") as td:
        # 1. Nominal mission completes cleanly
        ok_res = run_mission(steps=4, weight=150, parallel=2, max_energy=2000, max_risk=200, root=td)
        if not ok_res.get("ok") or ok_res.get("total_energy") != 600 or ok_res.get("safest") != "dry_run":
            return 0

        # 2. Excessive energy breaches guardian ceiling -> automatic swarm E-stop
        abort_res = run_mission(steps=20, weight=500, parallel=1, max_energy=2000, max_risk=200, root=td)
        if abort_res.get("ok") or not abort_res.get("aborted") or abort_res.get("reason") != "energy_ceiling_breached":
            return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    res = run_mission()
    print(json.dumps(res, sort_keys=True))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
