#!/usr/bin/env python3
"""integral_calculus.py — Signature mathematical mechanics for Integral Intelligence (∫).

All calculations use pure integer arithmetic (zero float drift):
  1. Mind Area (∫ w·dt)       — cumulative area under each organ's weight curve
  2. Derivative Trigger (d/dt)— spike detector switching mode on rapid change
  3. Resonance Echo           — decaying warm priming (250 -> 125 -> 0) across neighbors
  4. ∫ / − Dual Dial          — explorer / balanced / monk personality modes
  5. Asymptote Guard (lim)    — hard ceiling guaranteeing runaway energy converges
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Tuple

ORGANS = ("mneme", "kerykon", "zeux", "cruor", "eikon")

# Neighbor echo topology: firing an organ warms linked organs for the next turn.
ECHO_LINKS: Dict[str, Tuple[str, ...]] = {
    "eikon": ("mneme", "cruor"),
    "cruor": ("mneme",),
    "zeux": ("mneme",),
    "kerykon": ("mneme",),
    "mneme": ("zeux",),
}

DUAL_MODES: Dict[str, Dict[str, Any]] = {
    "explorer": {"max_active": 3, "kerykon_policy": "confirm", "pressure_floor": 0},
    "balanced": {"max_active": 2, "kerykon_policy": "confirm", "pressure_floor": 0},
    "monk":     {"max_active": 1, "kerykon_policy": "deny",    "pressure_floor": 2},
}


class MindArea:
    """Cumulative integral ∫ w_k · dt across turns in integer units."""

    def __init__(self) -> None:
        self.area: Dict[str, int] = {o: 0 for o in ORGANS}

    def integrate(self, weights: Dict[str, int], dt: int = 1) -> None:
        step = max(1, int(dt))
        for o in ORGANS:
            self.area[o] += max(0, int(weights.get(o, 0))) * step

    def snapshot(self) -> Dict[str, Any]:
        total = sum(self.area.values())
        pct = {
            o: ((self.area[o] * 100) // total if total > 0 else 0)
            for o in ORGANS
        }
        return {"area": dict(self.area), "total": total, "share_pct": pct}


def derivative_spike(samples: List[Tuple[int, int]], threshold: int) -> Dict[str, Any]:
    """Compute integer rate-of-change |Δv / Δt| across the last two (t, v) samples."""
    if len(samples) < 2:
        return {"slope": 0, "spike": False}
    (t0, v0), (t1, v1) = samples[-2], samples[-1]
    dt = t1 - t0
    if dt <= 0:
        return {"slope": 0, "spike": False}
    dv = v1 - v0
    slope = abs(dv) // dt
    return {"slope": slope, "delta": dv, "spike": slope >= threshold}


class ResonanceEcho:
    """Tracks decaying warm-priming echo weights (250 -> 125 -> 0) between turns."""

    def __init__(self) -> None:
        self.echo: Dict[str, int] = {o: 0 for o in ORGANS}

    def decay(self) -> None:
        for o in ORGANS:
            cur = self.echo[o]
            nxt = cur // 2
            self.echo[o] = 0 if nxt < 100 else nxt

    def pulse(self, active_organs: List[str], strength: int = 250) -> None:
        self.decay()
        for o in active_organs:
            for neighbor in ECHO_LINKS.get(o, ()):
                self.echo[neighbor] = max(self.echo[neighbor], strength)

    def current(self) -> Dict[str, int]:
        return dict(self.echo)


def dual_dial(mode: str, requested_scar: str, max_active: int) -> Dict[str, Any]:
    """Apply the ∫ / − personality dial (explorer | balanced | monk)."""
    cfg = DUAL_MODES.get(mode.strip().lower(), DUAL_MODES["balanced"])
    final_max = min(max(1, int(max_active)), cfg["max_active"])
    if requested_scar == "deny" or cfg["kerykon_policy"] == "deny":
        final_scar = "deny"
    elif requested_scar == "allow" and cfg["kerykon_policy"] == "confirm":
        final_scar = "confirm"
    else:
        final_scar = requested_scar
    return {
        "mode": mode if mode in DUAL_MODES else "balanced",
        "max_active": final_max,
        "scar_decision": final_scar,
        "pressure_floor": cfg["pressure_floor"],
    }


def asymptote_guard(current_energy: int, added_energy: int, ceiling: int = 5000) -> int:
    """Softly clamp cumulative energy so loops converge strictly <= ceiling."""
    if ceiling <= 0:
        return 0
    if current_energy >= ceiling:
        return ceiling
    headroom = ceiling - current_energy
    # Damped step: add at most half the remaining headroom when past 50% ceiling.
    step = max(0, int(added_energy))
    if current_energy >= (ceiling // 2):
        step = min(step, max(1, headroom // 2))
    return min(ceiling, current_energy + step)


def selftest() -> int:
    # 1. Mind Area ∫ w·dt
    ma = MindArea()
    ma.integrate({"zeux": 1000, "mneme": 1000}, dt=2)
    ma.integrate({"eikon": 1000}, dt=1)
    snap = ma.snapshot()
    if snap["total"] != 5000 or snap["share_pct"]["zeux"] != 40 or snap["share_pct"]["eikon"] != 20:
        return 0

    # 2. Derivative spike d/dt
    d_calm = derivative_spike([(0, 100), (10, 95)], threshold=5)
    if d_calm["spike"] is not False:
        return 0
    d_hot = derivative_spike([(10, 95), (12, 75)], threshold=5)
    if d_hot["spike"] is not True or d_hot["slope"] != 10:
        return 0

    # 3. Resonance echo decay: 250 -> 125 -> 0
    re_echo = ResonanceEcho()
    re_echo.pulse(["eikon"], strength=250)
    if re_echo.current()["mneme"] != 250 or re_echo.current()["cruor"] != 250:
        return 0
    re_echo.decay()
    if re_echo.current()["mneme"] != 125:
        return 0
    re_echo.decay()
    if re_echo.current()["mneme"] != 0:
        return 0

    # 4. ∫ / − Dual dial
    monk = dual_dial("monk", "allow", 3)
    if monk["max_active"] != 1 or monk["scar_decision"] != "deny":
        return 0
    exp = dual_dial("explorer", "confirm", 3)
    if exp["max_active"] != 3 or exp["scar_decision"] != "confirm":
        return 0

    # 5. Asymptote guard converges below ceiling
    e = 3000
    for _ in range(5):
        e = asymptote_guard(e, 2000, ceiling=5000)
        if e > 5000:
            return 0
    if e <= 3000 or e >= 5000:
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"modes": list(DUAL_MODES.keys()), "symbol": "∫"}, sort_keys=True))
