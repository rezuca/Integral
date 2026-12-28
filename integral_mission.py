#!/usr/bin/env python3
"""integral_mission.py — Deterministic Behavior Tree engine for Integral (∫) robotics.

Supports pure-integer ticks with fail-safe preconditions:
  - Status codes: SUCCESS, FAILURE, RUNNING, ESTOP
  - Nodes: Condition, Action, Sequence, Selector, SafetyGuard
  - Zero external deps; every tick emits a compact trace list for Mneme/dream logs
"""

from __future__ import annotations

import json
import sys
from typing import Any, Callable, Dict, List

SUCCESS = "SUCCESS"
FAILURE = "FAILURE"
RUNNING = "RUNNING"
ESTOP = "ESTOP"

Blackboard = Dict[str, Any]
TickFn = Callable[[Blackboard], str]


class Node:
    def __init__(self, name: str) -> None:
        self.name = name

    def tick(self, bb: Blackboard, trace: List[str]) -> str:
        raise NotImplementedError


class Condition(Node):
    def __init__(self, name: str, pred: Callable[[Blackboard], bool]) -> None:
        super().__init__(name)
        self._pred = pred

    def tick(self, bb: Blackboard, trace: List[str]) -> str:
        res = SUCCESS if self._pred(bb) else FAILURE
        trace.append(f"{self.name}:{res}")
        return res


class Action(Node):
    def __init__(self, name: str, fn: TickFn) -> None:
        super().__init__(name)
        self._fn = fn

    def tick(self, bb: Blackboard, trace: List[str]) -> str:
        res = self._fn(bb)
        trace.append(f"{self.name}:{res}")
        return res


class Sequence(Node):
    def __init__(self, name: str, children: List[Node]) -> None:
        super().__init__(name)
        self.children = children

    def tick(self, bb: Blackboard, trace: List[str]) -> str:
        for child in self.children:
            res = child.tick(bb, trace)
            if res != SUCCESS:
                return res
        return SUCCESS


class Selector(Node):
    def __init__(self, name: str, children: List[Node]) -> None:
        super().__init__(name)
        self.children = children

    def tick(self, bb: Blackboard, trace: List[str]) -> str:
        for child in self.children:
            res = child.tick(bb, trace)
            if res != FAILURE:
                return res
        return FAILURE


class SafetyGuard(Node):
    """Hard E-stop / battery-floor / Scar precondition wrapping any subtree."""

    def __init__(self, name: str, child: Node, *, min_battery_pct: int = 10) -> None:
        super().__init__(name)
        self.child = child
        self.min_battery_pct = int(min_battery_pct)

    def tick(self, bb: Blackboard, trace: List[str]) -> str:
        if bb.get("estop", False):
            trace.append(f"{self.name}:{ESTOP}")
            return ESTOP
        if int(bb.get("battery_pct", 100)) < self.min_battery_pct:
            trace.append(f"{self.name}:LOW_BATT")
            return FAILURE
        if bb.get("scar_decision") == "deny":
            trace.append(f"{self.name}:SCAR_DENY")
            return FAILURE
        return self.child.tick(bb, trace)


def run_mission(root: Node, bb: Blackboard) -> Dict[str, Any]:
    trace: List[str] = []
    status = root.tick(bb, trace)
    return {"ok": status in (SUCCESS, RUNNING), "status": status, "trace": trace}


def selftest() -> int:
    def move_to_dock(bb: Blackboard) -> str:
        bb["docked"] = True
        return SUCCESS

    tree = SafetyGuard(
        "guard",
        Selector(
            "root",
            [
                Sequence("patrol", [Condition("clear_path", lambda b: int(b.get("obstacle_mm", 999)) > 400), Action("step", lambda b: RUNNING)]),
                Sequence("fallback_dock", [Action("dock", move_to_dock)]),
            ],
        ),
        min_battery_pct=15,
    )

    # Clear path -> RUNNING patrol
    r1 = run_mission(tree, {"obstacle_mm": 900, "battery_pct": 80})
    if r1["status"] != RUNNING:
        return 0
    # Blocked path -> fallback selector docks
    bb2: Blackboard = {"obstacle_mm": 200, "battery_pct": 80}
    r2 = run_mission(tree, bb2)
    if r2["status"] != SUCCESS or not bb2.get("docked"):
        return 0
    # E-stop active -> immediate ESTOP
    r3 = run_mission(tree, {"estop": True, "battery_pct": 80})
    if r3["status"] != ESTOP:
        return 0
    # Low battery -> FAILURE before touching actuators
    r4 = run_mission(tree, {"battery_pct": 5, "obstacle_mm": 900})
    if r4["status"] != FAILURE:
        return 0
    # Scar deny -> FAILURE before touching actuators
    r5 = run_mission(tree, {"battery_pct": 80, "scar_decision": "deny"})
    if r5["status"] != FAILURE:
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_mission.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
