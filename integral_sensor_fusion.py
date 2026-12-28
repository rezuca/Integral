#!/usr/bin/env python3
"""integral_sensor_fusion.py — Pure-integer robotics sensor fusion & safety envelope.

Deterministic across MCUs, Termux ARM64, and x86_64 (zero floats, zero deps):
  1. Integer Complementary Filter (IMU gyro + accel attitude in millidegrees)
  2. Integer 1D Kalman Filter (fixed-point x1000 for range / velocity estimation)
  3. 8-sector LiDAR/ultrasonic obstacle map (min_dist_mm & safest heading sector)
  4. Kinematic safety envelope (clamps linear/angular speed near obstacles)
"""

from __future__ import annotations

import json
import sys
from typing import Dict, List


class IntegerComplementaryFilter:
    """Fuses gyro rate (mdeg/s) and accel angle (mdeg) with alpha in [0, 1000]."""

    def __init__(self, *, alpha: int = 980) -> None:
        self.alpha = max(0, min(1000, int(alpha)))
        self.angle_mdeg = 0

    def update(self, gyro_mdeg_s: int, accel_mdeg: int, dt_ms: int) -> int:
        dt = max(1, int(dt_ms))
        gyro_delta = (int(gyro_mdeg_s) * dt) // 1000
        predicted = self.angle_mdeg + gyro_delta
        self.angle_mdeg = (self.alpha * predicted + (1000 - self.alpha) * int(accel_mdeg)) // 1000
        return self.angle_mdeg


class IntegerKalman1D:
    """Scaled fixed-point (x1000) 1D Kalman filter for range/odometry smoothing."""

    def __init__(self, *, init_x: int = 0, init_p: int = 1000, q: int = 50, r: int = 200) -> None:
        self.x = int(init_x)
        self.p = max(1, int(init_p))
        self.q = max(0, int(q))
        self.r = max(1, int(r))

    def update(self, measurement: int) -> int:
        # Predict
        p_pred = self.p + self.q
        # Kalman gain scaled x1000
        k_scaled = (p_pred * 1000) // (p_pred + self.r)
        # Update state and covariance
        self.x = self.x + (k_scaled * (int(measurement) - self.x)) // 1000
        self.p = max(1, ((1000 - k_scaled) * p_pred) // 1000)
        return self.x


def obstacle_sector_map(distances_mm: List[int], *, danger_mm: int = 400) -> Dict[str, object]:
    """Summarize 8-sector range readings (front=0, clockwise) and pick safest heading."""
    if not distances_mm:
        return {"ok": False, "error": "empty scan"}
    safe_dists = [max(0, int(d)) for d in distances_mm]
    min_d = min(safe_dists)
    max_d = max(safe_dists)
    best_sector = safe_dists.index(max_d)
    blocked = [i for i, d in enumerate(safe_dists) if d < int(danger_mm)]
    return {
        "ok": True,
        "sectors": len(safe_dists),
        "min_dist_mm": min_d,
        "max_dist_mm": max_d,
        "safest_sector": best_sector,
        "blocked_sectors": blocked,
        "danger": min_d < int(danger_mm),
    }


def clamp_velocity(
    cmd_linear_mm_s: int,
    cmd_angular_mdeg_s: int,
    nearest_obstacle_mm: int,
    *,
    stop_mm: int = 250,
    slow_mm: int = 1000,
    max_linear_mm_s: int = 1200,
    max_angular_mdeg_s: int = 90000,
) -> Dict[str, int]:
    """Clamp robot velocity smoothly as obstacle distance shrinks (integer math)."""
    lin = max(-int(max_linear_mm_s), min(int(max_linear_mm_s), int(cmd_linear_mm_s)))
    ang = max(-int(max_angular_mdeg_s), min(int(max_angular_mdeg_s), int(cmd_angular_mdeg_s)))
    dist = max(0, int(nearest_obstacle_mm))

    # Forward motion must respect stop/slow envelope; reverse stays capped conservatively.
    if lin > 0:
        if dist <= int(stop_mm):
            lin = 0
        elif dist < int(slow_mm):
            span = max(1, int(slow_mm) - int(stop_mm))
            scale = ((dist - int(stop_mm)) * 1000) // span
            lin = (lin * scale) // 1000

    return {"linear_mm_s": lin, "angular_mdeg_s": ang}


def selftest() -> int:
    cf = IntegerComplementaryFilter(alpha=900)
    a1 = cf.update(10000, 1000, 100)  # gyro_delta=1000, accel=1000
    if a1 != 1000:
        return 0

    kf = IntegerKalman1D(init_x=1000, init_p=500, q=50, r=200)
    v1 = kf.update(1200)
    if not (1000 < v1 < 1200):
        return 0

    omap = obstacle_sector_map([200, 350, 900, 1500, 1200, 800, 600, 450], danger_mm=400)
    if not omap["ok"] or omap["safest_sector"] != 3 or not omap["danger"] or omap["blocked_sectors"] != [0, 1]:
        return 0

    # Stop inside stop_mm
    c_stop = clamp_velocity(1000, 5000, 200, stop_mm=250, slow_mm=1000)
    if c_stop["linear_mm_s"] != 0:
        return 0
    # Halfway in slow zone -> ~500 mm/s
    c_slow = clamp_velocity(1000, 5000, 625, stop_mm=250, slow_mm=1000)
    if not (490 <= c_slow["linear_mm_s"] <= 510):
        return 0
    # Clear ahead -> full commanded speed
    c_full = clamp_velocity(1000, 5000, 2000, stop_mm=250, slow_mm=1000)
    if c_full["linear_mm_s"] != 1000:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_sensor_fusion.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
