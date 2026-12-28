#!/usr/bin/env python3
"""integral_organs.py — Live organ registry and availability probe for Integral Intelligence (∫).

Discovers real local commands/endpoints via environment variables or PATH,
returning accurate availability flags so offline organs cleanly stay at weight 0.
Zero external dependencies; never uses shell=True.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from typing import Any, Callable, Dict, List

DEFAULT_ENV_CMDS: Dict[str, str] = {
    "mneme": "INTEGRAL_MNEME_CMD",
    "zeux": "INTEGRAL_ZEUX_CMD",
    "cruor": "INTEGRAL_CRUOR_CMD",
    "eikon": "INTEGRAL_EIKON_CMD",
    "kinesis": "INTEGRAL_KINESIS_CMD",
    "kerykon": "INTEGRAL_KERYKON_CMD",
}

DEFAULT_BINS: Dict[str, List[str]] = {
    "mneme": ["mneme"],
    "zeux": ["zeux"],
    "cruor": ["cruor"],
    "eikon": ["eikon"],
    "kinesis": ["kinesis"],
    "kerykon": ["kerykon"],
}

Handler = Callable[[Dict[str, Any]], Any]


def _resolve_cmd(organ: str) -> List[str] | None:
    env_key = DEFAULT_ENV_CMDS.get(organ)
    if env_key:
        raw = os.environ.get(env_key, "").strip()
        if raw:
            return shlex.split(raw)

    for candidate in DEFAULT_BINS.get(organ, []):
        found = shutil.which(candidate)
        if found:
            return [found]

    return None


def probe_availability() -> Dict[str, bool]:
    """Return {organ: True/False} based on real local commands or env overrides."""
    return {organ: (_resolve_cmd(organ) is not None) for organ in DEFAULT_ENV_CMDS}


def _make_handler(organ: str) -> Handler:
    def _run(payload: Dict[str, Any]) -> Dict[str, Any]:
        cmd = _resolve_cmd(organ)
        if not cmd:
            return {"organ": organ, "status": "offline", "output": ""}

        text = str(payload.get("text", "")).strip()
        full_cmd = cmd + ([text] if text else [])
        try:
            proc = subprocess.run(
                full_cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            )
            return {
                "organ": organ,
                "status": "ok" if proc.returncode == 0 else "error",
                "returncode": proc.returncode,
                "output": proc.stdout.strip(),
                "error": proc.stderr.strip(),
            }
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"organ": organ, "status": "error", "output": "", "error": str(exc)}

    return _run


def build_handlers() -> Dict[str, Handler]:
    """Build real subprocess-backed handlers for all registered organs."""
    return {organ: _make_handler(organ) for organ in DEFAULT_ENV_CMDS}


def selftest() -> int:
    avail = probe_availability()
    if "kinesis" not in avail or set(avail.keys()) != set(DEFAULT_ENV_CMDS.keys()):
        return 0

    old = os.environ.get("INTEGRAL_ZEUX_CMD")
    os.environ["INTEGRAL_ZEUX_CMD"] = "python3 -c 'import sys; print(\"zeux:\" + sys.argv[1])'"
    try:
        live = probe_availability()
        if not live["zeux"]:
            return 0
        handlers = build_handlers()
        out = handlers["zeux"]({"text": "ping"})
        if out["status"] != "ok" or out["output"] != "zeux:ping":
            return 0
    finally:
        if old is None:
            os.environ.pop("INTEGRAL_ZEUX_CMD", None)
        else:
            os.environ["INTEGRAL_ZEUX_CMD"] = old

    handlers = build_handlers()
    offline_res = handlers["eikon"]({"text": "draw"})
    if offline_res["organ"] != "eikon" or offline_res["status"] not in ("offline", "ok", "error"):
        return 0

    return 1


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    import json

    print(json.dumps(probe_availability(), sort_keys=True))
