#!/usr/bin/env python3
"""integral_preflight.py — One-command pre-flight readiness check for Integral (∫).

Runs before live deployment or hardware attach:
  - Invariant audit (stdlib-only, no /tmp/, versionless docs, SHA-256 manifest)
  - Deterministic 1,300-case fuzz suite (CAN CRC-8, velocity clamp, shield, DWA)
  - Closed-loop robotics simulation dry run (A*, odometry, E-stop, black-box)
  - Local ecosystem, Termux:API, and USB/UART serial port discovery
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

import integral_audit
import integral_connect
import integral_fuzz
import integral_serial
import integral_sim
import integral_termux


def run_preflight() -> Dict[str, Any]:
    audit = integral_audit.audit_repo()
    fuzz = integral_fuzz.run_fuzz(seed=1337)
    sim = integral_sim.run_simulation()
    eco = integral_connect.discover(check_tcp=False)
    termux = integral_termux.probe_termux()
    ports = integral_serial.list_serial_ports()

    ready = bool(audit.get("ok") and fuzz.get("ok") and sim.get("ok"))
    return {
        "ready": ready,
        "audit_ok": bool(audit.get("ok")),
        "fuzz_ok": bool(fuzz.get("ok")),
        "sim_ok": bool(sim.get("ok")),
        "sim_blackbox_head": sim.get("blackbox_head", ""),
        "ecosystem_found": eco.get("count", 0),
        "serial_ports": ports,
        "termux_caps": termux,
        "issues": audit.get("issues", []),
    }


def selftest() -> int:
    res = run_preflight()
    return 1 if res.get("ready") and res.get("audit_ok") and res.get("fuzz_ok") and res.get("sim_ok") else 0


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(run_preflight(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
