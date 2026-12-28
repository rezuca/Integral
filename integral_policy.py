#!/usr/bin/env python3
"""integral_policy.py — Titanium & Scar live policy hook for Integral Intelligence (∫).

Runs titanium_bin on integral_router.ti / scar_policy.ti when present on the host,
and falls back cleanly to the deterministic Python boundary decision when absent.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any, Dict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROUTER_TI = os.path.join(BASE_DIR, "integral_router.ti")


def find_titanium_bin() -> str | None:
    env_bin = os.environ.get("TITANIUM_BIN", "").strip()
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    return shutil.which("titanium_bin")


def find_scar_policy_ti() -> str | None:
    env_path = os.environ.get("SCAR_POLICY_TI", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    return None


def verify_titanium_router(router_ti: str = DEFAULT_ROUTER_TI) -> Dict[str, Any]:
    """Run titanium_bin against integral_router.ti if installed on this host."""
    ti_bin = find_titanium_bin()
    if not ti_bin:
        return {"available": False, "ok": False, "reason": "titanium_bin not found"}
    if not os.path.isfile(router_ti):
        return {"available": True, "ok": False, "reason": "integral_router.ti missing"}

    try:
        proc = subprocess.run(
            [ti_bin, "run", router_ti],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        out = proc.stdout.strip()
        return {
            "available": True,
            "ok": proc.returncode == 0,
            "output": out,
            "error": proc.stderr.strip(),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": True, "ok": False, "reason": str(exc)}


def evaluate_scar(fallback_decision: str, text: str = "") -> Dict[str, Any]:
    """Return final Scar decision, consulting live scar_policy.ti when configured."""
    ti_bin = find_titanium_bin()
    scar_ti = find_scar_policy_ti()

    if ti_bin and scar_ti:
        try:
            proc = subprocess.run(
                [ti_bin, "run", scar_ti],
                check=False,
                capture_output=True,
                text=True,
                timeout=15,
            )
            out = proc.stdout.strip().lower()
            if proc.returncode == 0 and out in ("allow", "confirm", "deny"):
                return {"engine": "titanium-scar", "decision": out}
            if proc.returncode == 0 and out == "1":
                return {"engine": "titanium-scar", "decision": fallback_decision}
        except (OSError, subprocess.TimeoutExpired):
            pass

    return {"engine": "fallback", "decision": fallback_decision}


def selftest() -> int:
    # Fallback decision must pass through unchanged when Titanium/Scar binaries are absent.
    res_allow = evaluate_scar("allow", "explain math")
    if res_allow["decision"] != "allow":
        return 0
    res_confirm = evaluate_scar("confirm", "send email")
    if res_confirm["decision"] != "confirm":
        return 0
    res_deny = evaluate_scar("deny", "rm -rf /")
    if res_deny["decision"] != "deny":
        return 0

    status = verify_titanium_router()
    if "available" not in status or "ok" not in status:
        return 0

    return 1


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(verify_titanium_router(), sort_keys=True))
