#!/usr/bin/env python3
"""integral_termux.py — Optional Termux:API bridge for Integral (∫).

Zero-dependency adapter that probes `termux-battery-status`, `termux-toast`,
and `termux-notification`. Always degrades cleanly when run outside Termux
or when Termux:API isn't installed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from typing import Any, Dict, List


def probe_termux() -> Dict[str, bool]:
    """Check which Termux:API commands are available on PATH."""
    return {
        "battery": shutil.which("termux-battery-status") is not None,
        "toast": shutil.which("termux-toast") is not None,
        "notification": shutil.which("termux-notification") is not None,
        "job_scheduler": shutil.which("termux-job-scheduler") is not None,
    }


def battery_state() -> Dict[str, Any]:
    """Return {available, charging, percentage, status} via termux-battery-status."""
    if shutil.which("termux-battery-status") is None:
        return {"available": False, "charging": False, "percentage": 0, "status": "unavailable"}
    try:
        proc = subprocess.run(
            ["termux-battery-status"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode != 0:
            return {"available": False, "charging": False, "percentage": 0, "status": "error"}
        data = json.loads(proc.stdout or "{}")
        status = str(data.get("status", "")).upper()
        plugged = str(data.get("plugged", "")).upper()
        charging = status in ("CHARGING", "FULL") or plugged in ("PLUGGED_AC", "PLUGGED_USB", "PLUGGED_WIRELESS")
        pct = max(0, min(100, int(data.get("percentage", 0))))
        return {"available": True, "charging": charging, "percentage": pct, "status": status or "UNKNOWN"}
    except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError):
        return {"available": False, "charging": False, "percentage": 0, "status": "error"}


def notify(title: str, content: str, *, toast: bool = False) -> Dict[str, Any]:
    """Send a local Termux notification or toast; safe no-op if unavailable."""
    safe_title = str(title)[:64]
    safe_body = str(content)[:240]
    if toast and shutil.which("termux-toast") is not None:
        try:
            subprocess.run(["termux-toast", f"{safe_title}: {safe_body}"], timeout=3, check=False)
            return {"ok": True, "channel": "toast"}
        except (OSError, subprocess.SubprocessError):
            return {"ok": False, "channel": "toast"}
    if shutil.which("termux-notification") is not None:
        try:
            subprocess.run(
                ["termux-notification", "--title", safe_title, "--content", safe_body],
                timeout=3,
                check=False,
            )
            return {"ok": True, "channel": "notification"}
        except (OSError, subprocess.SubprocessError):
            return {"ok": False, "channel": "notification"}
    return {"ok": False, "channel": "none"}


def selftest() -> int:
    caps = probe_termux()
    if set(caps.keys()) != {"battery", "toast", "notification", "job_scheduler"}:
        return 0
    batt = battery_state()
    if "charging" not in batt or "percentage" not in batt:
        return 0
    res = notify("Integral", "test", toast=True)
    if "ok" not in res or "channel" not in res:
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) == 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    if len(argv) >= 2 and argv[1] == "battery":
        print(json.dumps(battery_state(), sort_keys=True))
        return 0
    print(json.dumps({"caps": probe_termux(), "battery": battery_state()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
