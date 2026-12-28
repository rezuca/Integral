#!/usr/bin/env python3
"""integral_watchdog.py — Pure-integer Python mirror of `integral_watchdog.h`.

Matches the freestanding C11 robotics safety supervisor bit-for-bit so Raspberry Pi /
Termux / desktop controllers enforce the exact same fault latches as ESP32 / STM32:
  1. Command heartbeat loss (wrap-safe 32-bit unsigned delta)
  2. Battery brownout with hysteresis (warn -> cutoff -> recover)
  3. Thermal derate & cutoff (tenths of degrees Celsius)
  4. Rotor stall detection (commanded motion with zero encoder progress)

IMPORTANT: Software safety supervisors supplement — never replace — a
physical hardware kill switch and fuse/BMS protection.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from typing import Any, Dict, List

WD_OK = 0
WD_FAULT_HEARTBEAT = 1 << 0
WD_FAULT_BATTERY = 1 << 1
WD_FAULT_THERMAL = 1 << 2
WD_FAULT_STALL = 1 << 3
WD_FAULT_ESTOP = 1 << 4

WD_WARN_NONE = 0
WD_WARN_BATTERY = 1 << 0
WD_WARN_THERMAL = 1 << 1

U32_MASK = 0xFFFFFFFF


@dataclass
class WatchdogConfig:
    cmd_timeout_ms: int = 500
    stall_timeout_ms: int = 800
    stall_cmd_min: int = 200
    bat_warn_mv: int = 11100
    bat_cutoff_mv: int = 10200
    bat_recover_mv: int = 11400
    temp_derate_c10: int = 650
    temp_cutoff_c10: int = 800
    derate_scale_permille: int = 500


class SafetyWatchdog:
    """Bit-exact integer parity mirror of `IntegralWatchdog` in `integral_watchdog.h`."""

    def __init__(self, cfg: WatchdogConfig | None = None, now_ms: int = 0) -> None:
        self.cfg = cfg or WatchdogConfig()
        self.last_cmd_ms = int(now_ms) & U32_MASK
        self.stall_start_ms = int(now_ms) & U32_MASK
        self.stall_armed = False
        self.faults = WD_OK
        self.warnings = WD_WARN_NONE
        self.scale_permille = 1000

    def feed_cmd(self, now_ms: int) -> None:
        self.last_cmd_ms = int(now_ms) & U32_MASK

    def trip_estop(self) -> None:
        self.faults |= WD_FAULT_ESTOP
        self.scale_permille = 0

    def reset(self, now_ms: int) -> None:
        self.faults = WD_OK
        self.warnings = WD_WARN_NONE
        self.last_cmd_ms = int(now_ms) & U32_MASK
        self.stall_start_ms = int(now_ms) & U32_MASK
        self.stall_armed = False
        self.scale_permille = 1000

    def update(
        self,
        now_ms: int,
        battery_mv: int,
        temp_c10: int,
        cmd_permille: int,
        enc_delta_ticks: int,
    ) -> int:
        now = int(now_ms) & U32_MASK
        bat = int(battery_mv)
        temp = int(temp_c10)
        cmd = int(cmd_permille)
        delta = int(enc_delta_ticks)

        if ((now - self.last_cmd_ms) & U32_MASK) > self.cfg.cmd_timeout_ms:
            self.faults |= WD_FAULT_HEARTBEAT

        if bat <= self.cfg.bat_cutoff_mv:
            self.faults |= WD_FAULT_BATTERY
            self.warnings |= WD_WARN_BATTERY
        elif bat <= self.cfg.bat_warn_mv:
            self.warnings |= WD_WARN_BATTERY
        elif bat >= self.cfg.bat_recover_mv:
            self.warnings &= ~WD_WARN_BATTERY

        if temp >= self.cfg.temp_cutoff_c10:
            self.faults |= WD_FAULT_THERMAL
            self.warnings |= WD_WARN_THERMAL
        elif temp >= self.cfg.temp_derate_c10:
            self.warnings |= WD_WARN_THERMAL
        else:
            self.warnings &= ~WD_WARN_THERMAL

        if abs(cmd) >= self.cfg.stall_cmd_min and delta == 0:
            if not self.stall_armed:
                self.stall_armed = True
                self.stall_start_ms = now
            elif ((now - self.stall_start_ms) & U32_MASK) >= self.cfg.stall_timeout_ms:
                self.faults |= WD_FAULT_STALL
        else:
            self.stall_armed = False

        if self.faults != WD_OK:
            self.scale_permille = 0
        elif (self.warnings & WD_WARN_THERMAL) != 0:
            self.scale_permille = max(0, min(1000, self.cfg.derate_scale_permille))
        else:
            self.scale_permille = 1000

        return self.faults

    def apply(self, cmd_permille: int) -> int:
        if self.faults != WD_OK:
            return 0
        prod = int(cmd_permille) * self.scale_permille
        # C11 trunc-toward-zero division semantics
        return int(prod / 1000) if prod < 0 else prod // 1000

    def status(self) -> Dict[str, Any]:
        return {
            "faults": self.faults,
            "warnings": self.warnings,
            "scale_permille": self.scale_permille,
            "ok": self.faults == WD_OK,
        }


def selftest() -> int:
    wd = SafetyWatchdog(now_ms=1000)

    wd.feed_cmd(1100)
    if wd.update(1100, 12200, 420, 600, 12) != WD_OK or wd.apply(600) != 600:
        return 0

    wd.feed_cmd(1200)
    if wd.update(1200, 12000, 680, 600, 10) != WD_OK or (wd.warnings & WD_WARN_THERMAL) == 0:
        return 0
    if wd.apply(600) != 300 or wd.apply(-600) != -300:
        return 0

    wd.feed_cmd(1300)
    if wd.update(1300, 10800, 420, 400, 8) != WD_OK or (wd.warnings & WD_WARN_BATTERY) == 0:
        return 0
    wd.feed_cmd(1400)
    if (wd.update(1400, 10000, 420, 400, 8) & WD_FAULT_BATTERY) == 0 or wd.apply(800) != 0:
        return 0

    wd.reset(2000)
    if (wd.update(2600, 12200, 400, 500, 5) & WD_FAULT_HEARTBEAT) == 0 or wd.apply(500) != 0:
        return 0

    wd.reset(3000)
    wd.feed_cmd(3000)
    if wd.update(3000, 12200, 400, 500, 0) != WD_OK:
        return 0
    wd.feed_cmd(3850)
    if (wd.update(3850, 12200, 400, 500, 0) & WD_FAULT_STALL) == 0:
        return 0

    # 32-bit wrap-around check (now_ms wraps past 0xFFFFFFFF)
    wd.reset(0xFFFFFF00)
    if wd.update(0x00000050, 12200, 400, 300, 4) != WD_OK:
        return 0

    wd.trip_estop()
    if (wd.faults & WD_FAULT_ESTOP) == 0 or wd.apply(1000) != 0:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(SafetyWatchdog().status(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
