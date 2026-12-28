#!/usr/bin/env python3
"""integral_compact.py — Atomic JSONL trace compaction for Integral Intelligence (∫)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from typing import Any, Dict, List

import integral_loop


def compact_traces(
    trace_path: str | None = None,
    *,
    max_entries: int = 200,
    ttl_seconds: int = 0,
    now_ts: int | None = None,
) -> Dict[str, Any]:
    """Prune expired entries and cap trace journal at max_entries atomically."""
    path = trace_path or integral_loop.default_trace_path()
    if not os.path.isfile(path):
        return {"ok": True, "before": 0, "after": 0, "dropped": 0}

    with open(path, "r", encoding="utf-8") as fh:
        raw_lines = [ln.strip() for ln in fh if ln.strip()]

    kept: List[str] = []
    cutoff = (int(time.time()) if now_ts is None else now_ts) - ttl_seconds if ttl_seconds > 0 else 0
    for ln in raw_lines:
        try:
            rec = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if ttl_seconds > 0 and int(rec.get("ts", 0)) < cutoff:
            continue
        kept.append(json.dumps(rec, separators=(",", ":"), sort_keys=True))

    if max_entries > 0 and len(kept) > max_entries:
        kept = kept[-max_entries:]

    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        for ln in kept:
            fh.write(ln + "\n")
    os.replace(tmp_path, path)

    return {
        "ok": True,
        "before": len(raw_lines),
        "after": len(kept),
        "dropped": len(raw_lines) - len(kept),
    }


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "trace.jsonl")
        now = 10000
        rows = [
            {"ts": now - 500, "source": "cli", "total": 1000},
            {"ts": now - 100, "source": "cli", "total": 2000},
            {"ts": now - 50, "source": "thal", "total": 3000},
            {"ts": now - 10, "source": "sensor", "total": 4000},
        ]
        with open(path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")

        res = compact_traces(path, max_entries=2, ttl_seconds=200, now_ts=now)
        if res["before"] != 4 or res["after"] != 2 or res["dropped"] != 2:
            return 0
        remaining = integral_loop.read_recent_traces(limit=10, trace_path=path)
        if len(remaining) != 2 or remaining[0]["total"] != 3000:
            return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(compact_traces(), sort_keys=True))
