#!/usr/bin/env python3
"""integral_sim.py — Deterministic closed-loop robotics simulator for Integral (∫).

Unifies the entire robotics stack in pure integer math (zero floats, zero deps):
  - `integral_motion`: OccupancyGrid + integer A* pathfinding
  - `integral_sensor_fusion`: 8-sector obstacle scan + kinematic velocity envelope
  - `integral_fleet`: DiffDriveOdom + HealthMonitor + SHA-256 BlackBoxRecorder
  - `integral_mission`: SafetyGuard + Behavior Tree execution
  - `integral_robotics`: EStop + XOR-checksummed actuator frames
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

import integral_fleet
import integral_mission
import integral_motion
import integral_robotics
import integral_sensor_fusion


def run_simulation(
    *,
    inject_estop_at: int | None = None,
    battery_mv: int = 11800,
    temp_dc: int = 380,
) -> Dict[str, Any]:
    grid = integral_motion.OccupancyGrid(6, 6)
    for ox, oy in ((2, 1), (2, 2), (2, 3)):
        grid.set_obstacle(ox, oy)
    path = integral_motion.astar_plan(grid, (0, 2), (5, 2))
    if not path:
        return {"ok": False, "error": "no path found"}

    odom = integral_fleet.DiffDriveOdom(wheelbase_mm=200, mm_per_tick_1000=1000)
    health = integral_fleet.HealthMonitor()
    blackbox = integral_fleet.BlackBoxRecorder(capacity=64)
    estop = integral_robotics.EStop()
    frames_out: List[str] = []

    def step_action(bb: Dict[str, Any]) -> str:
        idx = int(bb["step_idx"])
        obstacle_mm = int(bb["obstacle_mm"])
        vel = integral_sensor_fusion.clamp_velocity(800, 0, obstacle_mm, stop_mm=250, slow_mm=1000)
        ticks = vel["linear_mm_s"] // 10  # 100ms control step in mm
        pose = odom.step(ticks, ticks)
        frames_out.append(integral_robotics.encode_frame("MOVE", vel["linear_mm_s"], idx))
        blackbox.record(
            {
                "step": idx,
                "x_mm": pose["x_mm"],
                "y_mm": pose["y_mm"],
                "vel_mm_s": vel["linear_mm_s"],
                "obstacle_mm": obstacle_mm,
            }
        )
        bb["last_vel"] = vel["linear_mm_s"]
        return integral_mission.SUCCESS

    tree = integral_mission.SafetyGuard(
        "sim_guard",
        integral_mission.Sequence("drive_step", [integral_mission.Action("act", step_action)]),
        min_battery_pct=15,
    )

    final_status = "COMPLETED"
    steps_done = 0
    for idx in range(len(path)):
        if inject_estop_at is not None and idx == inject_estop_at:
            estop.trip("sim_inject")
        verdict = health.evaluate(battery_mv, temp_dc, 400)
        obstacle_mm = 1500 if idx < 3 else 700
        bb: Dict[str, Any] = {
            "step_idx": idx,
            "obstacle_mm": obstacle_mm,
            "battery_pct": 85,
            "estop": estop.tripped or verdict["status"] == "estop",
            "scar_decision": "allow",
        }
        res = integral_mission.run_mission(tree, bb)
        if res["status"] == integral_mission.ESTOP:
            final_status = "ESTOP"
            break
        if res["status"] != integral_mission.SUCCESS:
            final_status = res["status"]
            break
        steps_done += 1

    return {
        "ok": final_status == "COMPLETED" if inject_estop_at is None else final_status == "ESTOP",
        "status": final_status,
        "path_len": len(path),
        "steps_done": steps_done,
        "pose": odom.pose(),
        "frames": len(frames_out),
        "blackbox_head": blackbox.head_hash(),
    }


def selftest() -> int:
    # 1. Determinism: two identical runs must produce the exact same black-box SHA-256 chain hash.
    r1 = run_simulation()
    r2 = run_simulation()
    if not r1["ok"] or r1["status"] != "COMPLETED":
        return 0
    if r1["blackbox_head"] != r2["blackbox_head"]:
        return 0
    if r1["steps_done"] != r1["path_len"] or r1["pose"]["x_mm"] <= 0:
        return 0

    # 2. E-stop injection stops execution immediately at step 2.
    re = run_simulation(inject_estop_at=2)
    if not re["ok"] or re["status"] != "ESTOP" or re["steps_done"] != 2:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(run_simulation(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
