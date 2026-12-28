#!/usr/bin/env python3
"""integral_dwa.py — Pure-integer Dynamic Window local obstacle-avoidance planner.

Samples candidate `(linear_mm_s, angular_mdeg_s)` velocity pairs, rolls each arc
forward using `integral_fleet`'s integer trig (`sin_1000`, `cos_1000`), discards
any arc violating `safety_radius_mm`, and selects the highest-scoring safe command.
Zero floats, zero external dependencies.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Tuple

import integral_fleet


def _dist2(ax: int, ay: int, bx: int, by: int) -> int:
    dx = ax - bx
    dy = ay - by
    return dx * dx + dy * dy


def choose_velocity(
    x_mm: int,
    y_mm: int,
    heading_mdeg: int,
    goal_x_mm: int,
    goal_y_mm: int,
    obstacles_mm: List[Tuple[int, int]],
    *,
    linear_candidates: Tuple[int, ...] = (0, 300, 600, 900),
    angular_candidates: Tuple[int, ...] = (-60000, -30000, 0, 30000, 60000),
    horizon_steps: int = 4,
    dt_ms: int = 200,
    safety_radius_mm: int = 300,
) -> Dict[str, Any]:
    safe_r2 = int(safety_radius_mm) * int(safety_radius_mm)
    best_score: int | None = None
    best_cmd = (0, 0)
    best_end = (int(x_mm), int(y_mm))

    for v in linear_candidates:
        for w in angular_candidates:
            px, py, ph = int(x_mm), int(y_mm), int(heading_mdeg)
            collided = False
            min_obs_d2 = 10**12
            for _ in range(max(1, int(horizon_steps))):
                ph = (ph + (int(w) * int(dt_ms)) // 1000) % 360000
                px += ((int(v) * int(dt_ms)) // 1000 * integral_fleet.cos_1000(ph)) // 1000
                py += ((int(v) * int(dt_ms)) // 1000 * integral_fleet.sin_1000(ph)) // 1000
                for ox, oy in obstacles_mm:
                    d2 = _dist2(px, py, int(ox), int(oy))
                    if d2 < min_obs_d2:
                        min_obs_d2 = d2
                    if d2 <= safe_r2:
                        collided = True
                        break
                if collided:
                    break
            if collided:
                continue

            goal_d2 = _dist2(px, py, int(goal_x_mm), int(goal_y_mm))
            # Prefer smaller goal distance, higher forward speed, and safer clearance.
            clearance_bonus = min(min_obs_d2 // 10000, 500)
            score = -(goal_d2 // 1000) + (int(v) // 2) + clearance_bonus
            if best_score is None or score > best_score:
                best_score = score
                best_cmd = (int(v), int(w))
                best_end = (px, py)

    return {
        "ok": best_score is not None,
        "linear_mm_s": best_cmd[0],
        "angular_mdeg_s": best_cmd[1],
        "predicted_x_mm": best_end[0],
        "predicted_y_mm": best_end[1],
        "stopped": best_score is None,
    }


def selftest() -> int:
    # 1. Clear straight path -> drives forward toward goal.
    c1 = choose_velocity(0, 0, 0, 2000, 0, [])
    if not c1["ok"] or c1["linear_mm_s"] <= 0 or c1["stopped"]:
        return 0

    # 2. Obstacle directly ahead at (400, 0) -> must steer around or stop (never collide).
    c2 = choose_velocity(0, 0, 0, 2000, 0, [(400, 0)], safety_radius_mm=300)
    if c2["ok"] and c2["linear_mm_s"] > 0 and c2["angular_mdeg_s"] == 0:
        return 0

    # 3. Boxed in on all sides -> returns safe stop (0, 0).
    box = [(100, 0), (-100, 0), (0, 100), (0, -100)]
    c3 = choose_velocity(0, 0, 0, 2000, 0, box, safety_radius_mm=300)
    if c3["linear_mm_s"] != 0 or not c3["stopped"]:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(choose_velocity(0, 0, 0, 2000, 0, [(600, 0)]), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
