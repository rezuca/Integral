#!/usr/bin/env python3
"""integral_fuzz.py — Deterministic fault-injection & fuzz suite for Integral (∫).

Runs seeded stress tests across safety-critical parsers, clamps, and planners:
  - 500 mutated/truncated 13-byte CAN frames -> fail closed, zero exceptions
  - 500 extreme obstacle/velocity combinations -> strict envelope invariants
  - 200 randomized control/bidi injection strings -> caught & never crashes
  - 100 random DWA obstacle clouds -> valid bounded output or safe stop
"""

from __future__ import annotations

import json
import random
import sys
from typing import Dict, List

import integral_can
import integral_dwa
import integral_sensor_fusion
import integral_shield


def run_fuzz(*, seed: int = 1337) -> Dict[str, object]:
    rng = random.Random(seed)
    can_checked = 0
    vel_checked = 0
    shield_checked = 0
    dwa_checked = 0

    # 1. CAN decoder fuzzing (valid + corrupted + truncated)
    base = integral_can.encode_packet(integral_can.MSG_VEL_CMD, 12, 400, -5000)
    for _ in range(500):
        mode = rng.randint(0, 2)
        if mode == 0:
            raw = bytes(rng.getrandbits(8) for _ in range(rng.randint(0, 20)))
            res = integral_can.decode_packet(raw)
            if res.get("ok") and len(raw) != integral_can.PACKET_LEN:
                return {"ok": False, "stage": "can_len"}
        elif mode == 1:
            mut = bytearray(base)
            idx = rng.randrange(len(mut))
            mut[idx] ^= 1 << rng.randrange(8)
            res = integral_can.decode_packet(bytes(mut))
            if res.get("ok"):
                return {"ok": False, "stage": "can_bitflip_accepted"}
        else:
            res = integral_can.decode_packet(base)
            if not res.get("ok"):
                return {"ok": False, "stage": "can_valid_rejected"}
        can_checked += 1

    # 2. Velocity clamp invariants
    for _ in range(500):
        cmd_l = rng.randint(-5000, 5000)
        cmd_a = rng.randint(-200000, 200000)
        dist = rng.randint(-500, 5000)
        out = integral_sensor_fusion.clamp_velocity(
            cmd_l, cmd_a, dist, stop_mm=250, slow_mm=1000, max_linear_mm_s=1200, max_angular_mdeg_s=90000
        )
        if abs(out["linear_mm_s"]) > 1200 or abs(out["angular_mdeg_s"]) > 90000:
            return {"ok": False, "stage": "vel_bound"}
        if cmd_l > 0 and max(0, dist) <= 250 and out["linear_mm_s"] != 0:
            return {"ok": False, "stage": "vel_stop_violated"}
        vel_checked += 1

    # 3. Shield fuzzing with invisible/bidi chars
    bad_chars = ("\x00", "\u200b", "\u202e", "\ufeff")
    for _ in range(200):
        bc = rng.choice(bad_chars)
        s = f"hello {bc} world"
        res = integral_shield.scan_input(s)
        if res.get("ok"):
            return {"ok": False, "stage": "shield_missed_control"}
        shield_checked += 1

    # 4. DWA fuzzing
    for _ in range(100):
        obs = [(rng.randint(-1500, 1500), rng.randint(-1500, 1500)) for _ in range(rng.randint(0, 6))]
        res = integral_dwa.choose_velocity(0, 0, rng.randint(0, 359999), 2000, 0, obs)
        if abs(res["linear_mm_s"]) > 900 or abs(res["angular_mdeg_s"]) > 60000:
            return {"ok": False, "stage": "dwa_bound"}
        dwa_checked += 1

    return {
        "ok": True,
        "seed": seed,
        "can_checked": can_checked,
        "vel_checked": vel_checked,
        "shield_checked": shield_checked,
        "dwa_checked": dwa_checked,
    }


def selftest() -> int:
    return 1 if run_fuzz().get("ok") else 0


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(run_fuzz(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
