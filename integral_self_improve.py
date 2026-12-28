#!/usr/bin/env python3
"""integral_self_improve.py — Bounded, reversible self-improvement loop for Integral (∫).

Improves tuning parameters strictly inside safe integer envelopes while keeping
all safety boundaries (Scar gates, E-stop, stop_mm, shield) IMMUTABLE:
  - Observes outcomes (`near_misses`, `error_rate_pct`, `timeouts`, `avg_energy`)
  - Proposes small clamped integer deltas to tunable parameters only
  - Every step writes an audit record and supports exact one-step `rollback()`
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

# Immutable safety floor/ceiling bounds — never bypassed by self-improvement.
TUNABLE_BOUNDS: Dict[str, tuple[int, int]] = {
    "slow_mm": (600, 1800),
    "max_active": (1, 4),
    "retry_cooldown_ms": (100, 2000),
    "pid_kp": (10, 500),
}

IMMUTABLE_KEYS = frozenset({"scar_decision", "estop", "stop_mm", "shield_enabled"})


class SelfImprover:
    """Deterministic, auditable, reversible integer parameter tuner."""

    def __init__(self, initial: Dict[str, int] | None = None) -> None:
        self.params: Dict[str, int] = {
            "slow_mm": 1000,
            "max_active": 2,
            "retry_cooldown_ms": 250,
            "pid_kp": 120,
        }
        if initial:
            for k, v in initial.items():
                if k in TUNABLE_BOUNDS:
                    lo, hi = TUNABLE_BOUNDS[k]
                    self.params[k] = max(lo, min(hi, int(v)))
        self.history: List[Dict[str, Any]] = []

    def _apply_delta(self, key: str, delta: int, reason: str, changes: List[Dict[str, Any]]) -> None:
        if key in IMMUTABLE_KEYS or key not in TUNABLE_BOUNDS:
            return
        lo, hi = TUNABLE_BOUNDS[key]
        old = self.params[key]
        new = max(lo, min(hi, old + int(delta)))
        if new != old:
            self.params[key] = new
            changes.append({"param": key, "from": old, "to": new, "reason": reason})

    def reflect_and_tune(self, metrics: Dict[str, int]) -> Dict[str, Any]:
        """Inspect recent metrics and apply small bounded improvements."""
        snapshot = dict(self.params)
        changes: List[Dict[str, Any]] = []

        near_misses = int(metrics.get("near_misses", 0))
        timeouts = int(metrics.get("timeouts", 0))
        steady_error = int(metrics.get("steady_error", 0))
        avg_energy = int(metrics.get("avg_energy", 0))

        # More near misses -> widen deceleration cushion smoothly.
        if near_misses >= 2:
            self._apply_delta("slow_mm", +150, "near_misses_high", changes)
        elif near_misses == 0 and avg_energy > 0 and avg_energy < 1500:
            self._apply_delta("slow_mm", -50, "clean_margin", changes)

        # Retry storms -> back off cooldown.
        if timeouts >= 3:
            self._apply_delta("retry_cooldown_ms", +150, "timeouts_high", changes)

        # Persistent tracking error -> nudge PID proportional gain modestly.
        if steady_error >= 50:
            self._apply_delta("pid_kp", +20, "steady_error_high", changes)

        # Heavy multi-organ saturation -> allow 1 more active organ (capped at 4).
        if avg_energy >= 3500:
            self._apply_delta("max_active", +1, "energy_saturated", changes)

        if changes:
            self.history.append({"prev": snapshot, "changes": changes})

        return {"ok": True, "changed": len(changes) > 0, "changes": changes, "params": dict(self.params)}

    def rollback(self) -> Dict[str, Any]:
        if not self.history:
            return {"ok": False, "error": "nothing_to_rollback"}
        last = self.history.pop()
        self.params = dict(last["prev"])
        return {"ok": True, "restored": dict(self.params), "reverted_changes": last["changes"]}


def selftest() -> int:
    si = SelfImprover()
    # 1. Near misses widen slow_mm safely
    r1 = si.reflect_and_tune({"near_misses": 3, "timeouts": 4, "steady_error": 80, "avg_energy": 3600})
    if not r1["changed"] or si.params["slow_mm"] != 1150 or si.params["retry_cooldown_ms"] != 400:
        return 0
    if si.params["pid_kp"] != 140 or si.params["max_active"] != 3:
        return 0

    # 2. Cannot exceed upper safety bound even after repeated stress
    for _ in range(20):
        si.reflect_and_tune({"near_misses": 5, "timeouts": 5, "steady_error": 100, "avg_energy": 5000})
    if si.params["slow_mm"] != 1800 or si.params["max_active"] != 4 or si.params["pid_kp"] != 500:
        return 0

    # 3. Exact rollback works
    prev_slow = si.history[-1]["prev"]["slow_mm"]
    rb = si.rollback()
    if not rb["ok"] or si.params["slow_mm"] != prev_slow:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(SelfImprover().reflect_and_tune({"near_misses": 2, "timeouts": 3}), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
