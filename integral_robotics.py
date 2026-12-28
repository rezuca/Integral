#!/usr/bin/env python3
"""integral_robotics.py — Pure-integer robotics supervisor layer for Integral (∫).

Includes:
  - Software E-stop latch (supplements — never replaces — a physical hardware E-stop)
  - Fixed-point integer PID controller (anti-windup + output clamp, zero float)
  - Heartbeat watchdog / dead-man timer
  - Fixed-capacity telemetry ring buffer (compact integer samples)
  - Checksummed ASCII command frames ($INT,cmd,val,seq*XX) for UART/serial links
  - Integer complementary sensor fusion
"""

from __future__ import annotations

import json
import sys
from collections import deque
from typing import Any, Deque, Dict, List


class EStop:
    """Latching software emergency stop. Blocks all actuation until explicitly reset."""

    def __init__(self) -> None:
        self.tripped = False
        self.reason = ""

    def trip(self, reason: str = "manual") -> None:
        self.tripped = True
        self.reason = reason

    def reset(self, confirm_owner: bool = False) -> bool:
        if not confirm_owner:
            return False
        self.tripped = False
        self.reason = ""
        return True

    def gate(self, command_value: int) -> int:
        return 0 if self.tripped else int(command_value)


class IntegerPID:
    """Fixed-point integer PID (scale=1000). Zero floating-point arithmetic."""

    def __init__(
        self,
        kp: int,
        ki: int,
        kd: int,
        *,
        scale: int = 1000,
        out_min: int = -1000,
        out_max: int = 1000,
        i_max: int = 5000,
    ) -> None:
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.scale = max(1, scale)
        self.out_min = out_min
        self.out_max = out_max
        self.i_max = max(0, i_max)
        self._integral = 0
        self._prev_err = 0

    def step(self, target: int, measured: int) -> int:
        err = target - measured
        self._integral = max(-self.i_max, min(self.i_max, self._integral + err))
        deriv = err - self._prev_err
        self._prev_err = err
        raw = (self.kp * err + self.ki * self._integral + self.kd * deriv) // self.scale
        return max(self.out_min, min(self.out_max, raw))


class Watchdog:
    """Dead-man heartbeat timer (integer milliseconds)."""

    def __init__(self, timeout_ms: int = 500) -> None:
        self.timeout_ms = max(1, timeout_ms)
        self._last_ms = 0

    def kick(self, now_ms: int) -> None:
        self._last_ms = int(now_ms)

    def expired(self, now_ms: int) -> bool:
        return (int(now_ms) - self._last_ms) > self.timeout_ms


class TelemetryRing:
    """Fixed-capacity ring buffer for compact integer robot telemetry."""

    def __init__(self, capacity: int = 64) -> None:
        self.capacity = max(1, capacity)
        self._buf: Deque[Dict[str, int]] = deque(maxlen=self.capacity)

    def push(self, ts_ms: int, batt_mv: int, temp_c10: int, x_mm: int, y_mm: int) -> None:
        self._buf.append(
            {
                "ts_ms": int(ts_ms),
                "batt_mv": int(batt_mv),
                "temp_c10": int(temp_c10),
                "x_mm": int(x_mm),
                "y_mm": int(y_mm),
            }
        )

    def latest(self) -> List[Dict[str, int]]:
        return list(self._buf)


def _xor_checksum(payload: str) -> str:
    acc = 0
    for ch in payload.encode("ascii"):
        acc ^= ch
    return f"{acc:02X}"


def encode_frame(cmd: str, value: int, seq: int) -> str:
    """Encode an ASCII UART/serial command frame with XOR checksum."""
    safe_cmd = "".join(c for c in cmd.upper() if c.isalnum() or c == "_") or "NOOP"
    body = f"INT,{safe_cmd},{int(value)},{int(seq)}"
    return f"${body}*{_xor_checksum(body)}\n"


def decode_frame(line: str) -> Dict[str, Any]:
    """Decode and verify a checksummed UART/serial command frame."""
    s = line.strip()
    if not s.startswith("$") or "*" not in s:
        return {"ok": False, "error": "bad framing"}
    body, chk = s[1:].rsplit("*", 1)
    if _xor_checksum(body) != chk.upper():
        return {"ok": False, "error": "bad checksum"}
    parts = body.split(",")
    if len(parts) != 4 or parts[0] != "INT":
        return {"ok": False, "error": "bad payload"}
    try:
        return {
            "ok": True,
            "cmd": parts[1],
            "value": int(parts[2]),
            "seq": int(parts[3]),
        }
    except ValueError:
        return {"ok": False, "error": "bad integer"}


def fuse_pair(sensor_a: int, sensor_b: int, weight_a: int = 700) -> int:
    """Integer complementary filter (weight_a in 0..1000)."""
    wa = max(0, min(1000, int(weight_a)))
    wb = 1000 - wa
    return (int(sensor_a) * wa + int(sensor_b) * wb) // 1000


def selftest() -> int:
    # 1. Software E-stop blocks actuation and requires owner confirm to reset.
    es = EStop()
    if es.gate(500) != 500:
        return 0
    es.trip("watchdog")
    if es.gate(500) != 0:
        return 0
    if es.reset(confirm_owner=False) is not False or not es.tripped:
        return 0
    if es.reset(confirm_owner=True) is not True or es.gate(500) != 500:
        return 0

    # 2. Integer PID moves toward target and stays clamped.
    pid = IntegerPID(kp=500, ki=50, kd=100, out_min=-1000, out_max=1000)
    out = pid.step(target=100, measured=0)
    if out <= 0 or out > 1000:
        return 0

    # 3. Watchdog heartbeat check.
    wd = Watchdog(timeout_ms=200)
    wd.kick(1000)
    if wd.expired(1150) is not False:
        return 0
    if wd.expired(1250) is not True:
        return 0

    # 4. Fixed-capacity telemetry ring wraps cleanly.
    ring = TelemetryRing(capacity=2)
    ring.push(1, 3800, 310, 0, 0)
    ring.push(2, 3790, 312, 10, 0)
    ring.push(3, 3780, 315, 20, 5)
    latest = ring.latest()
    if len(latest) != 2 or latest[0]["ts_ms"] != 2 or latest[1]["x_mm"] != 20:
        return 0

    # 5. Checksummed command frame round-trip and tamper rejection.
    frame = encode_frame("DRIVE", 450, 7)
    dec = decode_frame(frame)
    if not dec["ok"] or dec["cmd"] != "DRIVE" or dec["value"] != 450 or dec["seq"] != 7:
        return 0
    if decode_frame(frame.replace("450", "999"))["ok"] is not False:
        return 0

    # 6. Integer complementary fusion.
    if fuse_pair(100, 200, weight_a=700) != 130:
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"ok": True, "module": "integral_robotics"}, sort_keys=True))
