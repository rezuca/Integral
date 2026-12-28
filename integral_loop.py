#!/usr/bin/env python3
"""integral_loop.py — Nema event emitter and Mneme trace journal for Integral Intelligence (∫).

Writes compact JSONL traces locally (respecting TMPDIR / cwd, never hardcoded /tmp)
and posts events to Nema on 127.0.0.1:7331 when NEMA_URL is reachable.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List

DEFAULT_NEMA_URL = os.environ.get("NEMA_URL", "http://127.0.0.1:7331/emit")


def default_trace_path() -> str:
    env_path = os.environ.get("INTEGRAL_TRACE_PATH", "").strip()
    if env_path:
        return env_path
    base = os.environ.get("TMPDIR") or tempfile.gettempdir() or "."
    return os.path.join(base, "integral_mneme_trace.jsonl")


def commit_trace(
    event: Dict[str, Any],
    trace_path: str | None = None,
) -> Dict[str, Any]:
    """Append a compact turn record to the local Mneme trace journal."""
    path = trace_path or default_trace_path()
    record = {
        "ts": int(time.time()),
        "source": event.get("source", "cli"),
        "scar_decision": event.get("scar_decision", "deny"),
        "total": event.get("total", 0),
        "executed": sorted(list(event.get("executed", {}).keys())),
        "held": list(event.get("held", [])),
        "skipped": list(event.get("skipped", [])),
    }
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n")
    return {"path": path, "record": record}


def read_recent_traces(
    limit: int = 5,
    trace_path: str | None = None,
) -> List[Dict[str, Any]]:
    """Read the last N trace records for lightweight recall."""
    path = trace_path or default_trace_path()
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    out: List[Dict[str, Any]] = []
    for ln in lines[-max(1, limit):]:
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def emit_nema(
    event: Dict[str, Any],
    url: str = DEFAULT_NEMA_URL,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Post an event JSON payload to Nema if reachable; never raise on offline bus."""
    token = os.environ.get("NEMA_TOKEN", "").strip()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(event, separators=(",", ":"), sort_keys=True).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"sent": True, "status": resp.status}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"sent": False, "reason": str(exc)}


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "trace.jsonl")
        sample = {
            "source": "thal",
            "scar_decision": "confirm",
            "total": 2500,
            "executed": {"mneme": "ok", "zeux": "ok"},
            "held": ["kerykon"],
            "skipped": ["cruor", "eikon"],
        }
        commit_trace(sample, trace_path=path)
        recent = read_recent_traces(limit=5, trace_path=path)
        if len(recent) != 1:
            return 0
        if recent[0]["held"] != ["kerykon"]:
            return 0

    # Offline Nema emit must degrade cleanly without raising.
    res = emit_nema({"ping": 1}, url="http://127.0.0.1:1/unreachable", timeout=0.3)
    if res.get("sent") is not False:
        return 0

    return 1


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(read_recent_traces(limit=5), sort_keys=True))
