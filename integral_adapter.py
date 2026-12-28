#!/usr/bin/env python3
"""integral_adapter.py — Zero-dependency Nema adapter for Integral Intelligence (∫).

Invokes the compiled integral_bridge binary, reads the canonical JSON plan,
and dispatches each organ strictly by its admitted integer weight:
  1000 -> run
   500 -> hold for explicit user confirmation
     0 -> sleep (skip)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any, Callable, Dict, List

DEFAULT_BRIDGE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "integral_bridge"
)

Handler = Callable[[Dict[str, Any]], Any]


def plan_event(
    source: str,
    *,
    need_reason: bool = True,
    need_voice: bool = False,
    need_image: bool = False,
    need_action: bool = False,
    need_mem: bool = True,
    available: Dict[str, bool] | None = None,
    scar_decision: str = "deny",
    max_active: int = 2,
    bridge_bin: str = DEFAULT_BRIDGE,
) -> Dict[str, Any]:
    """Call integral_bridge with explicit integer flags and return the JSON plan."""
    avail = {
        "zeux": True,
        "cruor": True,
        "eikon": True,
        "kerykon": True,
        "mneme": True,
    }
    if available:
        avail.update(available)

    cmd: List[str] = [
        bridge_bin,
        "--source", source,
        "--need-reason", "1" if need_reason else "0",
        "--need-voice", "1" if need_voice else "0",
        "--need-image", "1" if need_image else "0",
        "--need-action", "1" if need_action else "0",
        "--need-mem", "1" if need_mem else "0",
        "--avail-zeux", "1" if avail["zeux"] else "0",
        "--avail-cruor", "1" if avail["cruor"] else "0",
        "--avail-eikon", "1" if avail["eikon"] else "0",
        "--avail-kerykon", "1" if avail["kerykon"] else "0",
        "--avail-mneme", "1" if avail["mneme"] else "0",
        "--scar", scar_decision,
        "--max-active", str(max(0, int(max_active))),
    ]

    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return json.loads(proc.stdout.strip())


def dispatch_plan(
    plan: Dict[str, Any],
    payload: Dict[str, Any],
    handlers: Dict[str, Handler],
) -> Dict[str, Any]:
    """Execute handlers for weight==1000, hold weight==500, skip weight==0."""
    weights: Dict[str, int] = plan.get("weights", {})
    executed: Dict[str, Any] = {}
    held: List[str] = []
    skipped: List[str] = []

    for organ in ("mneme", "kerykon", "zeux", "cruor", "eikon"):
        w = int(weights.get(organ, 0))
        if w == 1000:
            fn = handlers.get(organ)
            if fn is not None:
                executed[organ] = fn(payload)
            else:
                skipped.append(organ)
        elif w == 500:
            held.append(organ)
        else:
            skipped.append(organ)

    return {
        "source": plan.get("source", "unknown"),
        "scar_decision": plan.get("scar_decision", "deny"),
        "total": plan.get("total", 0),
        "executed": executed,
        "held": held,
        "skipped": skipped,
    }


def emit_to_nema(result: Dict[str, Any]) -> str:
    """Serialize dispatch outcome as a single-line JSON event for Nema."""
    return json.dumps(result, separators=(",", ":"), sort_keys=True)


def selftest(bridge_bin: str = DEFAULT_BRIDGE) -> int:
    """Verify end-to-end routing: run (1000), hold (500), skip (0)."""
    plan = plan_event(
        "thal",
        need_reason=True,
        need_voice=True,
        need_image=True,
        need_action=True,
        need_mem=True,
        scar_decision="confirm",
        max_active=2,
        bridge_bin=bridge_bin,
    )

    if plan["weights"]["mneme"] != 1000:
        return 0
    if plan["weights"]["kerykon"] != 500:
        return 0
    if plan["weights"]["zeux"] != 1000:
        return 0
    if plan["weights"]["cruor"] != 1000:
        return 0
    if plan["weights"]["eikon"] != 0:
        return 0
    if plan["total"] != 3500:
        return 0

    calls: List[str] = []
    handlers: Dict[str, Handler] = {
        name: (lambda _p, n=name: calls.append(n) or f"{n}:ok")
        for name in ("mneme", "kerykon", "zeux", "cruor", "eikon")
    }
    res = dispatch_plan(plan, {"text": "ping"}, handlers)

    if calls != ["mneme", "zeux", "cruor"]:
        return 0
    if res["held"] != ["kerykon"]:
        return 0
    if res["skipped"] != ["eikon"]:
        return 0

    # Deny case: kerykon must never execute or be held.
    deny_plan = plan_event(
        "sensor",
        need_reason=True,
        need_action=True,
        need_mem=True,
        scar_decision="deny",
        max_active=2,
        bridge_bin=bridge_bin,
    )
    if deny_plan["weights"]["kerykon"] != 0:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) == 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1

    plan = plan_event(
        "cli",
        need_reason=True,
        need_voice=False,
        need_image=False,
        need_action=True,
        need_mem=True,
        scar_decision="confirm",
        max_active=2,
    )
    handlers: Dict[str, Handler] = {
        "mneme": lambda p: "recall:ok",
        "zeux": lambda p: "reason:ok",
        "cruor": lambda p: "voice:ok",
        "eikon": lambda p: "image:ok",
        "kerykon": lambda p: "action:ok",
    }
    result = dispatch_plan(plan, {"text": "hello"}, handlers)
    print(emit_to_nema(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
