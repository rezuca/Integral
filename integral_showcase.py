#!/usr/bin/env python3
"""integral_showcase.py — Zero-residue end-to-end showcase runner for Integral (∫).

Executes the entire Python self-evolution, genome sync, swarm mission, and
robotics watchdog stack inside a temporary directory so nothing is left on disk:
  1. Preflight (audit + 1,300-case fuzz + closed-loop robotics sim)
  2. Pulse (auto-seed + red-team 1000/1000 + bounded RSI + SHA-256 hash chain)
  3. Cross-device genome export -> import verification
  4. Multi-sub-bot swarm mission (`scout -> planner -> guardian`)
  5. Watchdog pure-integer parity selftest
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List

import integral_genome
import integral_grow
import integral_preflight
import integral_pulse
import integral_rsi
import integral_swarm_mission
import integral_watchdog


def run_showcase() -> Dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="integral_showcase_") as td:
        dev_a = os.path.join(td, "device_a")
        dev_b = os.path.join(td, "device_b")

        grow_a = integral_grow.GrowEngine(root=os.path.join(dev_a, "skills"))
        rsi_a = integral_rsi.RSIEngine(grow=grow_a, root=os.path.join(dev_a, "rsi"))
        pulse_log = os.path.join(dev_a, "pulse_log.jsonl")

        # 1. Preflight
        pf = integral_preflight.run_preflight()

        # 2. Pulse + chain verify
        pulse = integral_pulse.run_pulse(rsi_gens=1, seed=42, grow=grow_a, rsi=rsi_a, log_path=pulse_log)
        pver = integral_pulse.verify_pulse_log(pulse_log)

        # 3. Cross-device genome export -> import
        gpath = os.path.join(td, "genome.json")
        gexp = integral_genome.export_genome(gpath, grow=grow_a, rsi=rsi_a, pulse_log=pulse_log)
        grow_b = integral_grow.GrowEngine(root=os.path.join(dev_b, "skills"))
        gimp = integral_genome.import_genome(gpath, grow=grow_b, require_redteam=True)

        # 4. Multi-sub-bot swarm mission
        swarm = integral_swarm_mission.run_mission(root=os.path.join(td, "swarm"))

        # 5. Python watchdog parity selftest
        wd_ok = integral_watchdog.selftest() == 1

        checks = {
            "preflight_ok": bool(pf.get("ready")),
            "pulse_ok": bool(pulse.get("ok") and pver.get("ok")),
            "genome_sync_ok": bool(gexp.get("ok") and gimp.get("ok") and not gimp.get("rejected")),
            "swarm_ok": bool(swarm.get("ok") and not swarm.get("aborted")),
            "watchdog_py_ok": wd_ok,
        }
        return {
            "all_ok": all(checks.values()),
            "checks": checks,
            "pulse_head": str(pver.get("head", "")),
            "genome_sha12": str(gexp.get("bundle_sha256", "")),
            "swarm_energy": int(swarm.get("total_energy", 0)),
            "swarm_safest": swarm.get("safest"),
            "redteam_scores": {k: int(v.get("score", 0)) for k, v in pulse.get("redteam", {}).items()},
        }


def selftest() -> int:
    res = run_showcase()
    return 1 if res.get("all_ok") else 0


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    res = run_showcase()
    print(json.dumps(res, sort_keys=True))
    return 0 if res.get("all_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
