#!/usr/bin/env python3
"""integral_fleet.py — Pure-integer differential-drive odometry, health monitor, & black-box recorder.

Zero floats at runtime, zero external dependencies, deterministic across MCUs,
Termux ARM64, and x86_64:
  - Integer trig lookup (`sin_1000`, `cos_1000`) with 5-degree knots & linear interp
  - `DiffDriveOdom`: tracks `(x_mm, y_mm, heading_mdeg)` from encoder ticks
  - `HealthMonitor`: battery mV, thermal dC, and loop-jitter safety verdicts
  - `BlackBoxRecorder`: bounded ring buffer with SHA-256 chain digest for replay
"""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any, Dict, List

# Exact round(sin(deg) * 1000) for deg = 0, 5, 10, ..., 90.
SIN_TABLE_5DEG = (
    0, 87, 174, 259, 342, 423, 500, 574, 643, 707,
    766, 819, 866, 906, 940, 966, 985, 996, 1000,
)


def _sin_q1_1000(mdeg: int) -> int:
    """First-quadrant sine [0..90000 mdeg] scaled x1000 using pure integers."""
    clamped = max(0, min(90000, int(mdeg)))
    idx = clamped // 5000
    rem = clamped - idx * 5000
    if idx >= 18:
        return 1000
    a = SIN_TABLE_5DEG[idx]
    b = SIN_TABLE_5DEG[idx + 1]
    return a + ((b - a) * rem) // 5000


def sin_1000(mdeg: int) -> int:
    """Pure-integer sine scaled x1000 for any angle in millidegrees."""
    ang = int(mdeg) % 360000
    if ang < 0:
        ang += 360000
    if ang <= 90000:
        return _sin_q1_1000(ang)
    if ang <= 180000:
        return _sin_q1_1000(180000 - ang)
    if ang <= 270000:
        return -_sin_q1_1000(ang - 180000)
    return -_sin_q1_1000(360000 - ang)


def cos_1000(mdeg: int) -> int:
    """Pure-integer cosine scaled x1000 for any angle in millidegrees."""
    return sin_1000(int(mdeg) + 90000)


class DiffDriveOdom:
    """Integer differential-drive odometry tracker in millimeters & millidegrees."""

    def __init__(self, *, wheelbase_mm: int = 200, mm_per_tick_1000: int = 1000) -> None:
        self.wheelbase_mm = max(1, int(wheelbase_mm))
        self.mm_per_tick_1000 = max(1, int(mm_per_tick_1000))
        self.x_mm = 0
        self.y_mm = 0
        self.heading_mdeg = 0

    def step(self, left_ticks: int, right_ticks: int) -> Dict[str, int]:
        d_left_mm = (int(left_ticks) * self.mm_per_tick_1000) // 1000
        d_right_mm = (int(right_ticks) * self.mm_per_tick_1000) // 1000
        d_center = (d_left_mm + d_right_mm) // 2
        # d_theta_rad * 57296 mdeg/rad = (d_right - d_left) * 57296 / wheelbase
        d_heading = ((d_right_mm - d_left_mm) * 57296) // self.wheelbase_mm
        mid_heading = self.heading_mdeg + d_heading // 2
        self.x_mm += (d_center * cos_1000(mid_heading)) // 1000
        self.y_mm += (d_center * sin_1000(mid_heading)) // 1000
        self.heading_mdeg = (self.heading_mdeg + d_heading) % 360000
        return self.pose()

    def pose(self) -> Dict[str, int]:
        return {"x_mm": self.x_mm, "y_mm": self.y_mm, "heading_mdeg": self.heading_mdeg}


class HealthMonitor:
    """Integer battery, thermal, and loop-jitter watchdog."""

    def __init__(
        self,
        *,
        warn_mv: int = 10800,
        crit_mv: int = 10200,
        warn_dc: int = 650,
        crit_dc: int = 800,
        max_jitter_us: int = 5000,
    ) -> None:
        self.warn_mv = int(warn_mv)
        self.crit_mv = int(crit_mv)
        self.warn_dc = int(warn_dc)
        self.crit_dc = int(crit_dc)
        self.max_jitter_us = int(max_jitter_us)

    def evaluate(self, batt_mv: int, temp_dc: int, jitter_us: int = 0) -> Dict[str, Any]:
        reasons: List[str] = []
        status = "ok"
        if int(batt_mv) <= self.crit_mv:
            status = "estop"
            reasons.append("battery_critical")
        elif int(batt_mv) <= self.warn_mv:
            status = "warn"
            reasons.append("battery_low")

        if int(temp_dc) >= self.crit_dc:
            status = "estop"
            reasons.append("thermal_critical")
        elif int(temp_dc) >= self.warn_dc and status == "ok":
            status = "warn"
            reasons.append("thermal_high")

        if int(jitter_us) > self.max_jitter_us and status == "ok":
            status = "warn"
            reasons.append("loop_jitter")

        return {"status": status, "reasons": reasons}


class BlackBoxRecorder:
    """Bounded SHA-256 hash-chained flight recorder for deterministic replay."""

    def __init__(self, *, capacity: int = 128) -> None:
        self.capacity = max(1, int(capacity))
        self.frames: List[Dict[str, Any]] = []
        self._prev_hash = "0" * 64

    def record(self, frame: Dict[str, int]) -> str:
        payload = json.dumps({"prev": self._prev_hash, "frame": frame}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        self._prev_hash = digest
        self.frames.append({"frame": dict(frame), "hash": digest})
        if len(self.frames) > self.capacity:
            self.frames.pop(0)
        return digest

    def head_hash(self) -> str:
        return self._prev_hash


def selftest() -> int:
    # 1. Integer trig checks
    if sin_1000(0) != 0 or sin_1000(90000) != 1000 or sin_1000(270000) != -1000:
        return 0
    if cos_1000(0) != 1000 or cos_1000(180000) != -1000:
        return 0

    # 2. Straight-line drive: 100 ticks @ 1mm/tick -> x=100, y=0, heading=0
    odom = DiffDriveOdom(wheelbase_mm=200, mm_per_tick_1000=1000)
    p = odom.step(100, 100)
    if p["x_mm"] != 100 or p["y_mm"] != 0 or p["heading_mdeg"] != 0:
        return 0

    # 3. Health monitor checks
    hm = HealthMonitor()
    if hm.evaluate(12000, 400, 500)["status"] != "ok":
        return 0
    if hm.evaluate(10600, 400, 500)["status"] != "warn":
        return 0
    if hm.evaluate(10000, 400, 500)["status"] != "estop":
        return 0
    if hm.evaluate(12000, 820, 500)["status"] != "estop":
        return 0

    # 4. Black-box recorder chain changes per frame & stays bounded
    bb = BlackBoxRecorder(capacity=3)
    h1 = bb.record({"ts_ms": 1, "x_mm": 0})
    h2 = bb.record({"ts_ms": 2, "x_mm": 50})
    h3 = bb.record({"ts_ms": 3, "x_mm": 100})
    h4 = bb.record({"ts_ms": 4, "x_mm": 150})
    if len(bb.frames) != 3 or len({h1, h2, h3, h4}) != 4 or bb.head_hash() != h4:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_fleet.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
