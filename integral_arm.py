#!/usr/bin/env python3
"""integral_arm.py — Pure-integer 2-link robotic arm workspace & trajectory guard.

Zero floats, zero `sqrt`, deterministic across Linux, macOS, Windows, Termux,
and MCUs (matches `integral_arm.h` exactly):
  - Squared-distance reachability check against `(link1_mm, link2_mm)`
  - Joint limit clamping in millidegrees
  - Velocity-limited linear joint trajectory interpolator
"""

from __future__ import annotations

import json
import sys
from typing import Dict, List


def reachable_2link(x_mm: int, y_mm: int, link1_mm: int, link2_mm: int) -> bool:
    """Zero-sqrt 2-link planar arm reachability test."""
    l1 = max(1, int(link1_mm))
    l2 = max(1, int(link2_mm))
    d2 = int(x_mm) * int(x_mm) + int(y_mm) * int(y_mm)
    outer = l1 + l2
    inner = abs(l1 - l2)
    return (inner * inner) <= d2 <= (outer * outer)


def clamp_joint_mdeg(angle_mdeg: int, min_mdeg: int = -180000, max_mdeg: int = 180000) -> int:
    return max(int(min_mdeg), min(int(max_mdeg), int(angle_mdeg)))


def step_toward(current_mdeg: int, target_mdeg: int, max_step_mdeg: int) -> int:
    """Move one deterministic velocity-limited step toward target."""
    step = max(1, int(max_step_mdeg))
    diff = int(target_mdeg) - int(current_mdeg)
    if diff > step:
        return int(current_mdeg) + step
    if diff < -step:
        return int(current_mdeg) - step
    return int(target_mdeg)


def plan_trajectory(
    start_j1: int,
    start_j2: int,
    goal_j1: int,
    goal_j2: int,
    *,
    max_step_mdeg: int = 15000,
    min_mdeg: int = -180000,
    max_mdeg: int = 180000,
    max_iters: int = 64,
) -> List[Dict[str, int]]:
    j1 = clamp_joint_mdeg(start_j1, min_mdeg, max_mdeg)
    j2 = clamp_joint_mdeg(start_j2, min_mdeg, max_mdeg)
    g1 = clamp_joint_mdeg(goal_j1, min_mdeg, max_mdeg)
    g2 = clamp_joint_mdeg(goal_j2, min_mdeg, max_mdeg)
    traj: List[Dict[str, int]] = [{"j1_mdeg": j1, "j2_mdeg": j2}]
    for _ in range(max(1, int(max_iters))):
        if j1 == g1 and j2 == g2:
            break
        j1 = step_toward(j1, g1, max_step_mdeg)
        j2 = step_toward(j2, g2, max_step_mdeg)
        traj.append({"j1_mdeg": j1, "j2_mdeg": j2})
    return traj


def selftest() -> int:
    if not reachable_2link(150, 0, 100, 100):
        return 0
    if reachable_2link(250, 0, 100, 100):
        return 0
    if reachable_2link(10, 0, 150, 100):
        return 0
    traj = plan_trajectory(0, 0, 45000, -30000, max_step_mdeg=15000)
    if len(traj) != 4:
        return 0
    if traj[-1] != {"j1_mdeg": 45000, "j2_mdeg": -30000}:
        return 0
    if step_toward(0, 100000, 20000) != 20000:
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_arm.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
